"""Offline provider, isolated configuration and ASGI client for Phase 2 tests."""

from contextlib import asynccontextmanager

import httpx

from nanobot.config.schema import Config
from nanobot.providers.base import LLMProvider, LLMResponse


class FixtureProvider(LLMProvider):
    def __init__(self, model="fixture"):
        super().__init__()
        self.model = model
        self.closed = 0

    def get_default_model(self):
        return self.model

    async def aclose(self):
        self.closed += 1

    async def chat(self, messages, **kwargs):
        assert self.closed == 0
        return LLMResponse(content=self.model)


def configuration(folder):
    config = Config()
    config.agents.defaults.workspace = str(folder)
    config.agents.defaults.model = "fixture"
    return config


@asynccontextmanager
async def client_for(app):
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
            yield client
