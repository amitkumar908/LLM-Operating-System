"""Message-bus HTTP adapter and public readiness contract."""

import asyncio
import json
import sqlite3
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, Request, Response
from loguru import logger
from pydantic import BaseModel, Field

from nanobot.api.security import require_owner
from nanobot.bus.queue import MessageBus
from nanobot.permissions.policy import C, decide
from nanobot.providers.errors import PUBLIC, Failure

router = APIRouter()

async def dispatch_outbound(bus: MessageBus, pending: dict[str, asyncio.Future[tuple[str, dict]]], inflight: set[str]) -> None:
    """Continuously consume outbound messages and resolve pending futures.

    This mirrors ChannelManager._dispatch_outbound() but instead of routing
    to Telegram/Discord/etc, it resolves per-request asyncio.Futures.
    """
    logger.info("Outbound dispatcher started")
    while True:
        try:
            msg = await asyncio.wait_for(
                bus.consume_outbound(), timeout=1.0,
            )
        except asyncio.TimeoutError:
            continue
        except asyncio.CancelledError:
            logger.info("Outbound dispatcher shutting down")
            break

        # Skip progress / tool-hint streaming events — we only want the
        # final response that signals the ReAct loop has completed.
        if msg.metadata.get("_progress"):
            continue

        # HTTP uses the same unique key for the reply destination and the pending future.
        session_key = msg.chat_id
        if msg.channel != "api" or msg.request_id != session_key.rpartition(":")[2]:
            continue
        inflight.discard(session_key)
        future = pending.get(session_key)
        if future and not future.done():
            try:
                future.set_result(decode_reply(msg))
            except HTTPException as exc:
                future.set_exception(exc)


def decode_reply(msg):
    usage = msg.metadata.get("_usage", {})
    safe_usage = {key: usage[key] for key in ("calls", "tools", "completed_tools", "retries", "corrections", "reserved_tokens",
                  "reused_reads", "synthesis_repairs", "scheduled_tools", "reported_calls", "input_tokens",
                  "output_tokens", "total_tokens", "elapsed_ms")
                  if key in usage and type(usage[key]) in (int, float)}
    if usage.get("count_method") in {"model_tokenizer_estimate", "utf8_byte_estimate"}:
        safe_usage["count_method"] = usage["count_method"]
    headers = {"X-Agent-Usage": json.dumps(safe_usage, separators=(",", ":"))} if safe_usage else {}
    if msg.metadata.get("_failed"):
        try:
            code = Failure(msg.metadata.get("_error"))
        except ValueError:
            code = Failure.UNAVAILABLE
        status, detail = PUBLIC[code]
        completed = safe_usage.get("completed_tools", 0)
        failed = usage.get("failed_operation")
        if completed and failed in ("read_file", "list_dir") and code in {Failure.DENIED, Failure.TOOL}:
            operation = "file read" if failed == "read_file" else "directory listing"
            detail = f"Partial result. {completed} completed before the failed {operation}. {detail}"
        raise HTTPException(status, detail, headers={**headers, "X-Agent-Error": code.value})
    else:
        return msg.content or "", headers


class ExecuteRequest(BaseModel):
    client_id: UUID | None = None
    prompt: str = Field(..., min_length=1, description="The user prompt to send to the agent.")
    user_id: str = Field(
        default="default",
        min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$",
        description="Unique identifier for the user / session.",
    )


class ExecuteResponse(BaseModel):
    response: str = Field(..., description="The agent's text response.")
    user_id: str = Field(..., description="Echo of the requesting user_id.")
    session_key: str = Field(..., description="The session key used for this interaction.")


# ---------------------------------------------------------------------------
# Compatibility waiter for the durable desktop scheduler
# ---------------------------------------------------------------------------
REQUEST_TIMEOUT_SECONDS = 900.0  # 15 minutes max for multi-step pipelines
MAX_INFLIGHT = 16


@router.post("/execute", response_model=ExecuteResponse)
async def execute(req: ExecuteRequest, request: Request, response: Response):
    """Compatibility waiter attached to the same admission service as saved runs."""
    from nanobot.api.library import storage
    from nanobot.api.runs import request_key, terminal_error
    from nanobot.session import run_store

    state = request.app.state
    with storage(request):
        client_id = request_key(request, req.client_id)
        rid, _ = state.runs.submit(request, "@api:" + req.user_id, client_id,
                                {"prompt": req.prompt, "user_id": req.user_id}, temporary=True)
        headers = {"X-Run-ID": rid, "Idempotency-Key": client_id, "Location": "/runs/" + rid}
        response.headers.update(headers)
        task = state.runs.jobs.get(rid)
        if task is not None:
            pending_key = uuid4().hex
            stopped = asyncio.get_running_loop().create_future()
            state.pending[pending_key] = stopped
            try:
                done, _ = await asyncio.wait({task, stopped}, timeout=REQUEST_TIMEOUT_SECONDS,
                                             return_when=asyncio.FIRST_COMPLETED)
                if not done:
                    raise HTTPException(504, "The run is still pending. Inspect its status or retry with the same request ID.",
                                        headers={**headers, "X-Agent-Error": "uncertain"})
                if stopped in done:
                    stopped.result()
                require_owner(request)
                try:
                    reply = task.result() if not task.cancelled() else None
                except HTTPException as exc:
                    exc.headers = {**headers, **(exc.headers or {})}
                    raise
                if reply:
                    content, stats = reply
                    response.headers.update(stats)
                    return ExecuteResponse(response=content, user_id=req.user_id, session_key=f"api:{req.user_id}:{rid}")
            finally:
                state.pending.pop(pending_key, None)
                stopped.cancel()
        row = run_store.view(state.history, rid)
        terminal_error(row, headers)
        raise HTTPException(410, "Temporary reply expired. The run receipt is available.", headers=headers)


# ---------------------------------------------------------------------------
# Health-check endpoint
# ---------------------------------------------------------------------------
@router.get("/health")
async def health(request: Request, workspace: bool = False,
                 notices_after: Annotated[int | None, Query(ge=0, le=2**53 - 1)] = None):
    """Basic health check."""
    state = request.app.state
    with state.audit.operation(C.HEALTH_READ, decide(C.HEALTH_READ, operator=True), "runtime"):
        ready = state.runtime is not None and state.runtime.routing_ready
        connectors = {}
        if "local_status" in state.connectors:
            connectors["local_status"] = state.connectors["local_status"]
        if any(name != "local_status" for name in state.connectors):
            connectors["legacy"] = "disabled"
        identity = {}
        if workspace:
            try:
                name = state.boundary.path("").name
            except (OSError, ValueError):
                name = None
            identity["rehearsal"] = bool(state.rehearsal)
            identity["workspace"] = {"available": name is not None, "name": name}
        if workspace and name is not None and notices_after is not None:
            from nanobot.api.desktop_notices import page

            try:
                identity["notices"] = await asyncio.to_thread(page, request, notices_after)
            except (sqlite3.Error, OSError, ValueError, HTTPException) as exc:
                if isinstance(exc, HTTPException) and exc.status_code == 401:
                    raise
                identity["notices"] = None
            require_owner(request)
        return {
            **identity,
            "status": "error" if state.provider_failed or (state.runtime is not None and not ready) else "ok",
            "profile": "configured" if state.configured else "local-read-only",
            "agent_ready": ready,
            "model": state.agent.model if state.agent else None,
            "bus_routing": ready,
            "connectors": connectors,
        }
