"""Contracts recorded against the Phase 1 checkpoint before moving the entry points."""

import pytest

import server
from nanobot.agent.loop import AgentLoop
from nanobot.bus.queue import MessageBus
from nanobot.providers.base import LLMProvider


@pytest.mark.parametrize("configured", [False, True])
def test_api_methods_and_paths(configured):
    schema = server.create_app(configured=configured).openapi()["paths"]
    expected = {
        "/health": {"get"}, "/execute": {"post"}, "/workspace/files": {"get"},
        "/workspace/files/read": {"get"}, "/session": {"post"}, "/actions": {"post"}, "/permissions": {"get"}, "/settings/models": {"get"}, "/settings/status": {"get"}, "/task-history": {"get"},
        "/actions/{run}/{choice}": {"post"}, "/audit": {"get"},
        "/library/conversations": {"get", "post"},
        "/library/conversations/{cid}": {"get", "patch", "delete"},
        "/library/conversations/{cid}/messages": {"get"},
        "/library/conversations/{cid}/export": {"get"},
        "/library/conversations/{cid}/turns": {"post"},
        "/library/conversations/{cid}/consolidate": {"post"},
        "/library/conversations/{cid}/memory": {"get", "post"},
        "/library/conversations/{cid}/memory/{mid}": {"patch", "delete"},
        "/library/conversations/{cid}/memory-page": {"get"},
        "/library/conversations/{cid}/memory-export": {"get"},
        "/library/conversations/{cid}/memory/{mid}/origin": {"get"},
        "/library/conversations/{cid}/memory/{mid}/link": {"post"},
        "/library/conversations/{cid}/memory-links/{mid}": {"delete"},
        "/library/documents/index": {"get", "post", "delete"},
        "/library/documents/search": {"post"},
        "/library/documents/citation": {"get"},
        "/library/palette-search": {"post"},
        "/library/history": {"delete"},
        "/conversations/{cid}/runs": {"post", "get"}, "/runs/{rid}": {"get"},
        "/runs/{rid}/events": {"get"}, "/runs/{rid}/cancel": {"post"}, "/runs/{rid}/approval": {"get"},
    }
    if configured:
        expected.update({
            "/config": {"get", "put"}, "/config/reload": {"post"},
            "/auth/google/start": {"post"}, "/auth/google/status": {"get"},
        })
    assert {path: set(methods) for path, methods in schema.items()} == expected


def test_direct_read_only_agent_contract(tmp_path):
    from unittest.mock import Mock

    agent = AgentLoop(
        MessageBus(), Mock(spec=LLMProvider), tmp_path / "runtime",
        model="fixture", read_only_root=tmp_path / "documents",
    )
    assert set(agent.tools.tool_names) == {"read_file", "list_dir"}
