"""Message-bus HTTP adapter and public readiness contract."""

import asyncio
import json
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from loguru import logger
from pydantic import BaseModel, Field

from nanobot.bus.events import InboundMessage
from nanobot.bus.queue import MessageBus
from nanobot.permissions.policy import C, audit_request, decide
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
                future.set_exception(HTTPException(status, detail, headers={**headers, "X-Agent-Error": code.value}))
            else:
                future.set_result((msg.content or "", headers))


class ExecuteRequest(BaseModel):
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
# POST /execute — Native MessageBus routing
# ---------------------------------------------------------------------------
REQUEST_TIMEOUT_SECONDS = 900.0  # 15 minutes max for multi-step pipelines
MAX_INFLIGHT = 16


@router.post("/execute", response_model=ExecuteResponse)
async def execute(req: ExecuteRequest, request: Request, response: Response):
    """Publish a prompt to the MessageBus and await the agent's response.

    The full ReAct loop (tool calling, multi-step reasoning) runs natively
    inside the AgentLoop.  This endpoint blocks until the final response is
    produced or the timeout is reached.
    """
    agent = request.app.state.agent
    pending = request.app.state.pending
    if agent is None:
        if request.app.state.provider_failed:
            raise HTTPException(503, "Configured provider could not initialize", headers={"X-Agent-Error": "configuration"})
        raise HTTPException(503, "No model configured for this profile", headers={"X-Agent-Error": "configuration"})
    if not request.app.state.runtime.routing_ready:
        raise HTTPException(503, "Runtime is unavailable")

    inflight = request.app.state.inflight
    if len(inflight) >= MAX_INFLIGHT:
        raise HTTPException(429, "Local runtime is busy")

    # Build a unique session key so concurrent requests don't collide.
    unique_id = audit_request.get() or uuid4().hex
    session_key = f"api:{req.user_id}:{unique_id}"

    # Create a future that the outbound dispatcher will resolve
    loop = asyncio.get_running_loop()
    future: asyncio.Future[tuple[str, dict]] = loop.create_future()
    pending[session_key] = future
    inflight.add(session_key)
    submitted = False

    try:
        # Publish the user's prompt to the bus as a native InboundMessage.
        # The AgentLoop.run() background task will pick it up.
        await agent.bus.publish_inbound(
            InboundMessage(
                channel="api",
                sender_id=req.user_id,
                chat_id=session_key,         # Embed session_key as chat_id for correlation
                content=req.prompt,
                session_key_override=session_key,
                request_id=unique_id,
                conversation_id=f"api:{req.user_id}",
            )
        )

        submitted = True
        # A disconnected waiter leaves its slot with the worker until a terminal reply.
        response_text, headers = await asyncio.wait_for(future, timeout=REQUEST_TIMEOUT_SECONDS)
        response.headers.update(headers)

    except asyncio.TimeoutError:
        logger.warning("Agent request timed out")
        raise HTTPException(
            status_code=504, headers={"X-Agent-Error": "uncertain"},
            detail=f"Agent did not respond within {REQUEST_TIMEOUT_SECONDS}s. "
                   "The task may still be running. Retrying can repeat its actions.",
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Request processing failed")
        raise HTTPException(
            status_code=500,
            detail="Agent processing failed",
        ) from exc
    finally:
        pending.pop(session_key, None)
        if not submitted:
            inflight.discard(session_key)

    return ExecuteResponse(
        response=response_text,
        user_id=req.user_id,
        session_key=session_key,
    )


# ---------------------------------------------------------------------------
# Health-check endpoint
# ---------------------------------------------------------------------------
@router.get("/health")
async def health(request: Request):
    """Basic health check."""
    state = request.app.state
    with state.audit.operation(C.HEALTH_READ, decide(C.HEALTH_READ, operator=True), "runtime"):
        ready = state.runtime is not None and state.runtime.routing_ready
        connectors = {}
        if "local_status" in state.connectors:
            connectors["local_status"] = state.connectors["local_status"]
        if any(name != "local_status" for name in state.connectors):
            connectors["legacy"] = "disabled"
        return {
            "status": "error" if state.provider_failed or (state.runtime is not None and not ready) else "ok",
            "profile": "configured" if state.configured else "local-read-only",
            "agent_ready": ready,
            "model": state.agent.model if state.agent else None,
            "bus_routing": ready,
            "connectors": connectors,
        }
