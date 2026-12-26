"""Direct OpenAI-compatible provider — bypasses LiteLLM."""

from __future__ import annotations

import uuid
from typing import Any

import httpx
from openai import AsyncOpenAI

from nanobot.permissions.network import local_client
from nanobot.providers.base import (
    LLMProvider,
    LLMResponse,
    ModelCapabilities,
    ToolCallRequest,
    reported_usage,
)
from nanobot.providers.errors import Failure, InferenceError, arguments


class CustomProvider(LLMProvider):

    def __init__(
        self, api_key: str = "no-key", api_base: str = "http://localhost:8000/v1",
        default_model: str = "default", *, http_client: httpx.AsyncClient | None = None,
    ):
        super().__init__(api_key, api_base)
        self.default_model = default_model
        self._owns_client = http_client is None
        # Keep affinity stable for this provider instance to improve backend cache locality.
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=api_base,
            http_client=http_client or local_client(),
            max_retries=0,
            timeout=30,
            default_headers={"x-session-affinity": uuid.uuid4().hex},
        )

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.close()

    async def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None,
                   model: str | None = None, max_tokens: int = 4096, temperature: float = 0.7,
                   reasoning_effort: str | None = None) -> LLMResponse:
        kwargs: dict[str, Any] = {
            "model": model or self.default_model,
            "messages": self._sanitize_empty_content(messages),
            "max_tokens": max(1, max_tokens),
            "temperature": temperature,
        }
        if reasoning_effort:
            kwargs["reasoning_effort"] = reasoning_effort
        if tools:
            kwargs.update(tools=tools, tool_choice="auto")
        try:
            return self._parse(await self._client.chat.completions.create(**kwargs))
        except Exception as exc:
            return LLMResponse.failed(exc)

    def _parse(self, response: Any) -> LLMResponse:
        choice = response.choices[0]
        msg = choice.message
        if getattr(msg, "refusal", None):
            raise InferenceError(Failure.REFUSAL)
        tool_calls = [
            ToolCallRequest(id=tc.id, name=tc.function.name,
                            arguments=arguments(tc.function.arguments))
            for tc in (msg.tool_calls or [])
        ]
        u = response.usage
        return LLMResponse(
            model=getattr(response, "model", None), content=msg.content, tool_calls=tool_calls,
            finish_reason=choice.finish_reason,
            usage=reported_usage(u),
            reasoning_content=getattr(msg, "reasoning_content", None) or None,
        )

    def capabilities(self, model):
        from urllib.parse import urlsplit

        host = urlsplit(self.api_base).hostname
        return ModelCapabilities(location="loopback" if host in {"127.0.0.1", "localhost", "::1"} else "remote")

    def get_default_model(self) -> str:
        return self.default_model
