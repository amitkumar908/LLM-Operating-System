"""Base LLM provider interface."""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from nanobot.providers.errors import Failure, InferenceError, classify


@dataclass
class ToolCallRequest:
    """A tool call request from the LLM."""
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    """Response from an LLM provider."""
    content: str | None
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    finish_reason: str = "stop"
    usage: dict[str, int] = field(default_factory=dict)
    reasoning_content: str | None = None  # Kimi, DeepSeek-R1 etc.
    thinking_blocks: list[dict] | None = None  # Anthropic extended thinking

    error: InferenceError | None = None
    provider: str | None = None
    model: str | None = None

    @classmethod
    def failed(cls, exc):
        return cls(None, finish_reason="error", error=classify(exc))

    @property
    def has_tool_calls(self) -> bool:
        """Check if response contains tool calls."""
        return len(self.tool_calls) > 0


@dataclass(frozen=True)
class ModelCapabilities:
    """None means unknown for the selected model. Protocol support is separate from qualification."""

    tool_calls: bool | None = None
    structured_output: bool | None = None
    streaming: bool = False
    usage_reporting: bool | None = None
    context_tokens: int | None = None
    location: str = "unspecified"


@dataclass(frozen=True)
class ModelRequest:
    messages: list[dict]
    tools: list[dict]
    model: str
    max_tokens: int
    temperature: float
    reasoning_effort: str | None = None


def reported_usage(raw):
    """Some adapters return partial counts. Preserve explicit zeros and omit unknown fields."""
    return {key: value for key in ("prompt_tokens", "completion_tokens", "total_tokens")
            if (value := getattr(raw, key, None)) is not None}


def visible_content(content):
    return re.sub(r"<think>[\s\S]*?(?:</think>|$)", "", content or "").strip()


def checked(result, *, on_usage=None):
    if not isinstance(result, LLMResponse):
        raise InferenceError(Failure.INVALID_RESPONSE)
    valid_usage = isinstance(result.usage, dict) and all(type(v) is int and v >= 0 for v in result.usage.values())
    # A rejected completion can still report tokens consumed by this attempt.
    if valid_usage and on_usage is not None:
        on_usage(result.usage)
    if result.error:
        raise result.error
    reasons = {"error": Failure.UNAVAILABLE, "content_filter": Failure.REFUSAL, "refusal": Failure.REFUSAL,
               "length": Failure.OUTPUT, "cancelled": Failure.CANCELLED}
    if result.finish_reason in reasons:
        raise InferenceError(reasons[result.finish_reason])
    if (result.finish_reason not in {"stop", "tool_calls", "function_call", "end_turn"}
            or not isinstance(result.tool_calls, list) or not isinstance(result.content, (str, type(None)))
            or not valid_usage):
        raise InferenceError(Failure.INVALID_RESPONSE)
    if (not isinstance(result.reasoning_content, (str, type(None)))
            or not isinstance(result.thinking_blocks, (list, type(None)))):
        raise InferenceError(Failure.INVALID_RESPONSE)
    if any(not isinstance(call, ToolCallRequest) for call in result.tool_calls):
        raise InferenceError(Failure.INVALID_RESPONSE)
    if not result.tool_calls:
        if result.finish_reason in {"tool_calls", "function_call"}:
            raise InferenceError(Failure.INVALID_RESPONSE)
        if not visible_content(result.content):
            raise InferenceError(Failure.EMPTY)
    return result


async def complete(provider, request: ModelRequest, *, on_usage=None):
    try:
        reply = await provider.chat(messages=request.messages, tools=request.tools, model=request.model,
                                    max_tokens=request.max_tokens, temperature=request.temperature,
                                    reasoning_effort=request.reasoning_effort)
        result = checked(reply, on_usage=on_usage)
        result.provider = type(provider).__name__
        result.model = result.model or request.model
        return result
    except InferenceError:
        raise
    except Exception as exc:
        raise classify(exc) from None


class LLMProvider(ABC):
    """
    Abstract base class for LLM providers.

    Implementations should handle the specifics of each provider's API
    while maintaining a consistent interface.
    """

    def __init__(self, api_key: str | None = None, api_base: str | None = None):
        self.api_key = api_key
        self.api_base = api_base

    def capabilities(self, model: str) -> ModelCapabilities:
        return ModelCapabilities()

    def count_input_tokens(self, messages, tools, model) -> int | None:
        """Optional local tokenizer for this exact model and wire format."""
        return None

    async def aclose(self) -> None:
        """Release resources owned by this provider, if any."""

    @staticmethod
    def _sanitize_empty_content(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Replace empty text content that causes provider 400 errors.

        Empty content can appear when MCP tools return nothing. Most providers
        reject empty-string content or empty text blocks in list content.
        """
        result: list[dict[str, Any]] = []
        for msg in messages:
            content = msg.get("content")

            if isinstance(content, str) and not content:
                clean = dict(msg)
                clean["content"] = None if (msg.get("role") == "assistant" and msg.get("tool_calls")) else "(empty)"
                result.append(clean)
                continue

            if isinstance(content, list):
                filtered = [
                    item for item in content
                    if not (
                        isinstance(item, dict)
                        and item.get("type") in ("text", "input_text", "output_text")
                        and not item.get("text")
                    )
                ]
                if len(filtered) != len(content):
                    clean = dict(msg)
                    if filtered:
                        clean["content"] = filtered
                    elif msg.get("role") == "assistant" and msg.get("tool_calls"):
                        clean["content"] = None
                    else:
                        clean["content"] = "(empty)"
                    result.append(clean)
                    continue

            if isinstance(content, dict):
                clean = dict(msg)
                clean["content"] = [content]
                result.append(clean)
                continue

            result.append(msg)
        return result

    @abstractmethod
    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
    ) -> LLMResponse:
        """
        Send a chat completion request.

        Args:
            messages: List of message dicts with 'role' and 'content'.
            tools: Optional list of tool definitions.
            model: Model identifier (provider-specific).
            max_tokens: Maximum tokens in response.
            temperature: Sampling temperature.

        Returns:
            LLMResponse with content and/or tool calls.
        """
        pass

    @abstractmethod
    def get_default_model(self) -> str:
        """Get the default model for this provider."""
        pass
