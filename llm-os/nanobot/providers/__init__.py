"""LLM provider abstraction module."""

from nanobot.providers.base import LLMProvider, LLMResponse

__all__ = ["LLMProvider", "LLMResponse", "LiteLLMProvider", "OpenAICodexProvider"]


def __getattr__(name: str):
    # Keep imports of provider interfaces offline while preserving public exports.
    if name == "LiteLLMProvider":
        from nanobot.providers.litellm_provider import LiteLLMProvider
        return LiteLLMProvider
    if name == "OpenAICodexProvider":
        from nanobot.providers.openai_codex_provider import OpenAICodexProvider
        return OpenAICodexProvider
    raise AttributeError(name)
