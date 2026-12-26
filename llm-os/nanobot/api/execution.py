"""Message-bus HTTP adapter and public readiness contract."""

import asyncio
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from loguru import logger
from pydantic import BaseModel, Field

from nanobot.bus.events import InboundMessage
from nanobot.bus.queue import MessageBus

router = APIRouter()

async def dispatch_outbound(bus: MessageBus, pending: dict[str, asyncio.Future[str]]) -> None:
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
            logger.debug("Skipping progress message for {}:{}", msg.channel, msg.chat_id)
            continue

        # HTTP uses the same unique key for the reply destination and the pending future.
        session_key = msg.chat_id
        if msg.channel != "api" or msg.request_id != session_key.rpartition(":")[2]:
            continue
        future = pending.get(session_key)
        if future and not future.done():
            future.set_result(msg.content or "")
            logger.debug("Resolved pending future for {}", session_key)
        else:
            logger.debug("No pending future for {} (unsolicited outbound)", session_key)


class ExecuteRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="The user prompt to send to the agent.")
    user_id: str = Field(
        default="default",
        min_length=1,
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


@router.post("/execute", response_model=ExecuteResponse)
async def execute(req: ExecuteRequest, request: Request):
    """Publish a prompt to the MessageBus and await the agent's response.

    The full ReAct loop (tool calling, multi-step reasoning) runs natively
    inside the AgentLoop.  This endpoint blocks until the final response is
    produced or the timeout is reached.
    """
    agent = request.app.state.agent
    pending = request.app.state.pending
    if agent is None:
        if request.app.state.provider_failed:
            raise HTTPException(503, "Configured provider could not initialize")
        raise HTTPException(503, "No model configured for this profile")
    if not request.app.state.runtime.routing_ready:
        raise HTTPException(503, "Runtime is unavailable")

    # Build a unique session key so concurrent requests don't collide.
    unique_id = uuid4().hex
    session_key = f"api:{req.user_id}:{unique_id}"

    # Create a future that the outbound dispatcher will resolve
    loop = asyncio.get_running_loop()
    future: asyncio.Future[str] = loop.create_future()
    pending[session_key] = future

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

        # Wait for the ReAct loop to finish and the dispatcher to resolve our future
        response_text = await asyncio.wait_for(future, timeout=REQUEST_TIMEOUT_SECONDS)

    except asyncio.TimeoutError:
        logger.warning("Request timed out for session_key={}", session_key)
        raise HTTPException(
            status_code=504,
            detail=f"Agent did not respond within {REQUEST_TIMEOUT_SECONDS}s. "
                   "The task may still be running. Retrying can repeat its actions.",
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Unexpected error for session_key={}", session_key)
        raise HTTPException(
            status_code=500,
            detail=f"Agent processing error: {exc}",
        ) from exc
    finally:
        pending.pop(session_key, None)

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
    ready = state.runtime is not None and state.runtime.routing_ready
    return {
        "status": "error" if state.provider_failed or (state.runtime is not None and not ready) else "ok",
        "profile": "configured" if state.configured else "local-read-only",
        "agent_ready": ready,
        "model": state.agent.model if state.agent else None,
        "bus_routing": ready,
        "connectors": state.connectors,
    }
