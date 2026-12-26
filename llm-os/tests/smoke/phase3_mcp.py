"""Opt-in offline smoke test with the optional MCP extra and its actual stdio child."""
import asyncio
from unittest.mock import AsyncMock

import httpx
import pytest

from nanobot.providers.base import LLMProvider, LLMResponse
from nanobot.server import create_app


class LocalFixture(LLMProvider):
    def get_default_model(self):
        return "fixture"

    async def chat(self, messages, **kwargs):
        return LLMResponse(content="fixture")


@pytest.mark.asyncio
async def test_approved_stdio_status_and_teardown(tmp_path, monkeypatch):
    from mcp.client import stdio

    from nanobot.agent.tools.base import ToolFailure

    launches = []
    launch = stdio._create_platform_compatible_process

    async def observe_launch(*args, **kwargs):
        env = kwargs["env"]
        assert "PHASE3_SENTINEL" not in env
        assert {k.upper() for k, value in env.items() if value} <= {"SYSTEMROOT", "WINDIR"}
        launches.append(True)
        return await launch(*args, **kwargs)

    monkeypatch.setattr(stdio, "_create_platform_compatible_process", observe_launch)

    monkeypatch.setenv("PHASE3_SENTINEL", "private-fixture")
    app = create_app(workspace=tmp_path, local_provider=LocalFixture())
    origin = "http://127.0.0.1:8000"
    async with app.router.lifespan_context(app), httpx.AsyncClient(base_url=origin,
            headers={"Origin": origin}, transport=httpx.ASGITransport(app)) as client:
        token = (await client.post("/session", json={"code": app.state.sessions.code})).json()["token"]
        client.headers["Authorization"] = f"Bearer {token}"
        registry = app.state.agent.tools
        tool = "mcp_local_status_status"
        assert tool not in registry
        result = await client.post("/actions", json={"operation": "enable", "target": "local-status"})
        item = result.json()
        assert tool not in registry
        enabled = await client.post(f"/actions/{item['run']}/approve", json={"approval": item["approval"]})
        assert enabled.is_success, enabled.text
        assert (await client.get("/health")).json()["connectors"]["local_status"] == "connected"
        assert "ready" == await registry.execute(tool, {})
        assert "denied" in await registry.execute(tool, {"content": "private-fixture"})
        monkeypatch.setattr(registry.get(tool), "_call", AsyncMock(side_effect=OSError()))
        assert isinstance(await registry.execute(tool, {}), ToolFailure)
        async with asyncio.timeout(5):
            while tool in registry:
                await asyncio.sleep(0.01)
        assert (await client.get("/health")).json()["connectors"]["local_status"] == "unavailable"
        retry = (await client.post("/actions", json={"operation": "enable", "target": "local-status"})).json()
        assert (await client.post(f"/actions/{retry['run']}/approve", json={"approval": retry["approval"]})).is_success
        assert "ready" == await registry.execute(tool, {})
        assert len(launches) == 2
    assert tool not in registry and list(tmp_path.iterdir()) == []
