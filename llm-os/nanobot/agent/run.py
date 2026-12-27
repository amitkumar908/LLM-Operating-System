"""Execution identity bound to an asyncio task and its children."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from nanobot.bus.events import InboundMessage
from nanobot.permissions.policy import audit_request


@dataclass(frozen=True, slots=True)
class RunContext:
    request_id: str
    run_id: str
    conversation_id: str
    session_key: str
    workspace: Path
    channel: str
    chat_id: str
    message_id: str | int | None
    _metadata: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    def reply_metadata(self) -> dict[str, Any]:
        """Give the originating channel its own copy of its delivery metadata."""
        return deepcopy(self._metadata)

    @classmethod
    def from_message(cls, msg: InboundMessage, workspace: Path, key: str | None) -> "RunContext":
        channel, chat_id = msg.channel, msg.chat_id
        if channel == "system":
            channel, chat_id = chat_id.split(":", 1) if ":" in chat_id else ("cli", chat_id)
        session = key or msg.session_key_override or f"{channel}:{chat_id}"
        return cls(msg.request_id or uuid4().hex, msg.durable_id or uuid4().hex, msg.conversation_id or session,
                   session, workspace, channel, chat_id, msg.metadata.get("message_id"), deepcopy(msg.metadata))


current_run: ContextVar[RunContext | None] = ContextVar("nanobot_run", default=None)


@contextmanager
def bind_run(run: RunContext) -> Iterator[RunContext]:
    token = current_run.set(run)
    audit_token = audit_request.set(run.request_id)
    try:
        yield run
    finally:
        current_run.reset(token)
        audit_request.reset(audit_token)
