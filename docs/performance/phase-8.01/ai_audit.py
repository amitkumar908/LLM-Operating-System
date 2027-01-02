"""Exercise the paired orchestration gate with a deterministic two-call provider."""

import asyncio
import time
from unittest.mock import patch
from uuid import uuid4

from bench import stats
from nanobot.agent.tools.filesystem import ReadFileTool
from nanobot.agent.tools.registry import ToolRegistry
from nanobot.api.application import create_app
from nanobot.providers.base import LLMResponse, ToolCallRequest
from phase2_support import FixtureProvider, client_for
from profile_v1 import profile


async def measure(root):
    docs = root / "read-workspace"
    docs.mkdir()
    note = docs / "survey.txt"
    note.write_text("Offline survey marker", encoding="utf8")
    provider = FixtureProvider()
    invocations = []

    async def respond(messages, tools=None, **kwargs):
        start = time.perf_counter()
        if messages[-1]["role"] == "tool":
            assert messages[-1]["content"] == note.read_text(encoding="utf8")
            result = LLMResponse(messages[-1]["content"])
        else:
            assert any(t["function"]["name"] == "read_file" for t in tools)
            result = LLMResponse(
                None,
                [ToolCallRequest(uuid4().hex, "read_file", {"path": note.name})],
                "tool_calls",
            )
        invocations.append((time.perf_counter() - start) * 1000)
        return result

    provider.chat = respond
    app = create_app(
        workspace=docs, history_directory=root / "private", local_provider=provider
    )
    rounds = []
    # This isolated process runs one request at a time. Pair the nested spans by call.
    dispatch = []
    read = []
    original_dispatch = ToolRegistry.execute
    original_read = ReadFileTool._execute

    async def observed_dispatch(registry, name, params):
        start = time.perf_counter()
        result = await original_dispatch(registry, name, params)
        assert name == "read_file"
        dispatch.append((time.perf_counter() - start) * 1000)
        return result

    async def observed_read(tool, *args, **kwargs):
        start = time.perf_counter()
        result = await original_read(tool, *args, **kwargs)
        read.append((time.perf_counter() - start) * 1000)
        return result

    with (
        patch.object(ToolRegistry, "execute", observed_dispatch),
        patch.object(ReadFileTool, "_execute", observed_read),
    ):
        async with client_for(app) as client:
            for _ in range(31):
                start = time.perf_counter()
                r = await client.post("/execute", json={"prompt": "Read survey.txt"})
                r.raise_for_status()
                assert r.json()["response"] == "Offline survey marker"
                rounds.append((time.perf_counter() - start) * 1000)
    assert len(dispatch) == len(read) == 31
    assert len(invocations) == 62
    frozen = root / "frozen"
    frozen.mkdir()
    replay = await profile(frozen, 2)
    return {
        "read_orchestration_ms": stats(rounds[1:]),
        "fixture_provider_ms": stats(invocations[2:]),
        "authorized_dispatch_ms": stats(dispatch[1:]),
        "read_body_ms": stats(read[1:]),
        "dispatch_outside_read_ms": stats(
            [d - r for d, r in zip(dispatch[1:], read[1:])]
        ),
        "first_read_ms": rounds[0],
        "frozen": replay,
        "conditions": "One warm-up plus 30 sequential authenticated ASGI reads. Independent frozen profiler has one warm-up and two measured rounds of 60. No live inference or provider-supplied token counts.",
    }


def run(root):
    return asyncio.run(measure(root))
