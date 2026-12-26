"""Message tool for sending messages to users."""

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Awaitable, Callable

from nanobot.agent.run import current_run
from nanobot.agent.tools.base import Tool
from nanobot.bus.events import OutboundMessage


class MessageTool(Tool):
    """Tool to send messages to users on chat channels."""

    def __init__(
        self,
        send_callback: Callable[[OutboundMessage], Awaitable[None]] | None = None,
        default_channel: str = "",
        default_chat_id: str = "",
        default_message_id: str | None = None,
    ):
        self._send_callback = send_callback
        self._destination = ContextVar("message_destination", default=(default_channel, default_chat_id, default_message_id))
        self._sent = ContextVar("message_sent", default=False)

    @property
    def _sent_in_turn(self) -> bool:
        return self._sent.get()

    @_sent_in_turn.setter
    def _sent_in_turn(self, value: bool) -> None:
        self._sent.set(value)

    def set_context(self, channel: str, chat_id: str, message_id: str | None = None) -> None:
        """Set the current message context."""
        self._destination.set((channel, chat_id, message_id))

    def set_send_callback(self, callback: Callable[[OutboundMessage], Awaitable[None]]) -> None:
        """Set the callback for sending messages."""
        self._send_callback = callback

    def start_turn(self) -> None:
        """Reset per-turn send tracking."""
        self._sent_in_turn = False

    @contextmanager
    def turn(self):
        token = self._sent.set(False)
        try:
            yield
        finally:
            self._sent.reset(token)

    @property
    def name(self) -> str:
        return "message"

    @property
    def description(self) -> str:
        return "Send a message to the user. Use this when you want to communicate something."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "The message content to send"
                },
                "channel": {
                    "type": "string",
                    "description": "Optional: target channel (telegram, discord, etc.)"
                },
                "chat_id": {
                    "type": "string",
                    "description": "Optional: target chat/user ID"
                },
                "media": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional: list of file paths to attach (images, audio, documents)"
                }
            },
            "required": ["content"]
        }

    async def _execute(
        self,
        content: str,
        channel: str | None = None,
        chat_id: str | None = None,
        message_id: str | None = None,
        media: list[str] | None = None,
        **kwargs: Any
    ) -> str:
        run = current_run.get()
        origin, destination, reply = (run.channel, run.chat_id, run.message_id) if run else self._destination.get()
        channel = channel or origin
        chat_id = chat_id or destination
        same_target = (channel, chat_id) == (origin, destination)
        metadata = run.reply_metadata() if run and same_target else {}
        if same_target:
            message_id = message_id or reply
        metadata["message_id"] = message_id

        if not channel or not chat_id:
            return "Error: No target channel/chat specified"

        if not self._send_callback:
            return "Error: Message sending not configured"

        msg = OutboundMessage(
            channel=channel,
            chat_id=chat_id,
            content=content,
            media=media or [],
            request_id=run.request_id if run else None,
            metadata=metadata,
        )

        try:
            await self._send_callback(msg)
            if same_target:
                self._sent_in_turn = True
            media_info = f" with {len(media)} attachments" if media else ""
            return f"Message sent to {channel}:{chat_id}{media_info}"
        except Exception as e:
            return f"Error sending message: {str(e)}"
