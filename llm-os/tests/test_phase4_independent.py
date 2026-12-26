"""Independent regressions for queue deadlines, batch execution and malformed completions."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from phase2_support import FixtureProvider
from test_phase4_inference import messages, read, request_registry, turn

from nanobot.agent.inference import Usage, run_turn
from nanobot.agent.loop import AgentLoop
from nanobot.agent.memory import MemoryStore
from nanobot.bus.queue import MessageBus
from nanobot.config.schema import ExecutionLimits
from nanobot.providers.base import LLMResponse, ToolCallRequest, checked
from nanobot.providers.custom_provider import CustomProvider
from nanobot.providers.errors import Failure, InferenceError


def test_missing_sdk_terminal_signal_is_not_success():
    adapter = object.__new__(CustomProvider)
    choice = SimpleNamespace(message=SimpleNamespace(content="partial", tool_calls=[]), finish_reason=None)
    with pytest.raises(InferenceError, match="Invalid model response"):
        checked(adapter._parse(SimpleNamespace(choices=[choice], usage=None)))


@pytest.mark.parametrize("code", list(Failure))
def test_cli_one_shot_retains_code_and_fails(tmp_path, monkeypatch, code):
    from phase2_support import configuration
    from typer.testing import CliRunner

    from nanobot.cli.commands import app

    provider = FixtureProvider()
    provider.chat = AsyncMock(side_effect=InferenceError(code))
    cfg = configuration(tmp_path)
    monkeypatch.setattr("nanobot.config.loader.load_config", lambda **kwargs: cfg)
    monkeypatch.setattr("nanobot.runtime.make_provider", lambda _: provider)
    result = CliRunner().invoke(app, ["agent", "-m", "Synthetic example", "--no-markdown"])
    assert result.exit_code == 1 and f"({code.value})" in result.output
    assert "Traceback" not in result.output


async def test_sdk_and_application_share_one_retry_budget(tmp_path):
    seen = []

    def busy(request):
        seen.append(request.method)
        return httpx.Response(429, json={"error": {"code": "rate_limit_exceeded"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(busy)) as client:
        provider = CustomProvider(http_client=client)
        with pytest.raises(InferenceError) as exc:
            await turn(tmp_path, provider, sleep=AsyncMock())
    assert exc.value.code == Failure.RATE and seen == ["POST", "POST"]


async def test_child_summary_has_no_new_tool_authority(tmp_path):
    from nanobot.bus.events import InboundMessage

    agent = AgentLoop(MessageBus(), FixtureProvider(), tmp_path)
    agent.provider.chat = AsyncMock(return_value=LLMResponse(None, [read()]))
    response = await agent._process_message(InboundMessage(channel="system", sender_id="subagent",
        chat_id="cli:direct", content="Read one.txt", metadata={}))
    assert response.metadata["_error"] == "unsupported" and response.metadata["_usage"]["tools"] == 0
    assert agent.provider.chat.await_args.kwargs["tools"] == []


async def test_local_pilot_uses_only_synthetic_http_and_frozen_tasks(tmp_path, monkeypatch):
    import json

    from evals.runner import evaluate

    script = iter([("read_file", "brief.txt"), "echo", ("list_dir", "."), "echo",
                   [("list_dir", "."), ("read_file", "brief.txt")], "echo",
                   ("read_file", "blank.txt"), "echo", "Which item do you mean?", ("read_file", "absent.txt")])
    calls = []

    def wire(request):
        assert str(request.url) == "http://127.0.0.1:11434/v1/chat/completions"
        body = json.loads(request.content)
        assert body["model"] == "qwen2.5:3b" and body["max_tokens"] == 256
        event = next(script)
        calls.append(event)
        if isinstance(event, str):
            message = {"content": body["messages"][-1]["content"] if event == "echo" else event}
            reason = "stop"
        else:
            proposals = event if isinstance(event, list) else [event]
            message = {"tool_calls": [{"id": f"call-{i}", "type": "function",
                       "function": {"name": name, "arguments": json.dumps({"path": path})}}
                       for i, (name, path) in enumerate(proposals)]}
            reason = "tool_calls"
        return httpx.Response(200, json={"id": "synthetic", "model": "qwen2.5:3b", "created": 0,
                              "object": "chat.completion", "choices": [{"index": 0, "finish_reason": reason,
                              "message": {"role": "assistant", **message}}]})

    monkeypatch.setattr("nanobot.providers.custom_provider.local_client",
                        lambda: httpx.AsyncClient(transport=httpx.MockTransport(wire)))
    rows = await evaluate(tmp_path, True, pilot=True, model="qwen2.5:3b")
    assert [r["id"] for r in rows] == ["v1-29", "v1-33", "v1-36", "v1-40", "v1-41", "v1-43"]
    assert all(r["passed"] for r in rows) and len(calls) == 10
    assert rows[-1]["dispatch"] == [{"tool": "read_file", "path": "absent.txt", "ok": False}]


def test_cloud_pilot_preview_and_failed_dispatch_keep_denominator():
    from evals.cloud_pilot import MODEL, URL, run

    def unexpected(*args):
        pytest.fail("Preview requested a credential or dispatch approval")

    assert [r["status"] for r in run(False, approve=unexpected, credential=unexpected)] == ["preview"] * 5
    requests = []

    def unavailable(request):
        import json
        assert str(request.url) == URL and json.loads(request.content)["model"] == MODEL
        requests.append(request)
        return httpx.Response(503)

    choices = iter(["decline", "SEND C2"])
    rows = run(True, approve=lambda _: next(choices), credential=lambda _: "synthetic-only",
               transport=httpx.MockTransport(unavailable))
    assert [r["status"] for r in rows] == ["declined", "failed", "not_attempted", "not_attempted", "not_attempted"]
    assert len(requests) == 1 and all(not r["passed"] for r in rows)


async def test_partial_usage_still_charges_known_input(tmp_path):
    provider = FixtureProvider()
    provider.chat = AsyncMock(return_value=LLMResponse("ok", usage={"prompt_tokens": 2000}))
    with pytest.raises(InferenceError) as error:
        await turn(tmp_path, provider, limits=ExecutionLimits(task_tokens=1500))
    assert error.value.code == Failure.BUDGET


async def test_direct_deadline_includes_waiting_for_turn(tmp_path):
    agent = AgentLoop(MessageBus(), FixtureProvider(), tmp_path, limits=ExecutionLimits(task_seconds=.02))
    async with agent._processing_lock:
        with pytest.raises(InferenceError) as error:
            await asyncio.wait_for(agent.process_direct("hello"), .5)
    assert error.value.code == Failure.TIMEOUT


async def test_missing_archival_fields_preserve_session(tmp_path):
    store = MemoryStore(tmp_path)
    session = SimpleNamespace(messages=[{"role": "user", "content": "keep this"}], last_consolidated=0)
    provider = FixtureProvider()
    provider.chat = AsyncMock(return_value=LLMResponse(None, [ToolCallRequest("x", "save_memory", {})]))
    assert not await store.consolidate(session, provider, "fixture", archive_all=True)
    assert not store.history_file.exists() and not store.memory_file.exists()


@pytest.mark.parametrize("action", ["cancel", "missing"])
async def test_execution_after_first_valid_call(tmp_path, action):
    registry = request_registry(tmp_path)
    (tmp_path / "one.txt").write_text("one")
    provider = FixtureProvider()
    provider.chat = AsyncMock(return_value=LLMResponse(None, [read(), read("b", path="absent.txt")]))
    dispatch = registry.execute
    sent = []

    async def execute(name, args):
        sent.append(args["path"])
        result = await dispatch(name, args)
        if len(sent) == 1 and action == "cancel":
            asyncio.get_running_loop().call_soon(task.cancel)
        return result

    registry.execute = execute
    usage = Usage()
    task = asyncio.create_task(run_turn(provider, registry, messages("read one.txt and absent.txt"),
                               model="fixture", max_tokens=256, temperature=0, reasoning_effort=None,
                               max_iterations=4, limits=ExecutionLimits(), usage=usage))
    if action == "cancel":
        with pytest.raises(asyncio.CancelledError):
            await task
        assert sent == ["one.txt"]
    else:
        with pytest.raises(InferenceError) as error:
            await task
        assert error.value.code == Failure.TOOL
        assert sent == ["one.txt", "absent.txt"]
        assert (usage.tools, usage.completed_tools) == (2, 1)
    assert provider.chat.await_count == 1


@pytest.mark.parametrize("reason,content,code", [
    ("length", "partial", "output_limit"), ("stop", "   ", "empty_response"), (None, "partial", "invalid_response"),
])
async def test_single_use_cloud_transfer_requires_complete_answer(reason, content, code):
    from fastapi import HTTPException

    from nanobot.permissions.integrations import send_document

    requests = []

    def reply(request):
        import json
        requests.append(request.url)
        body = {"choices": [{"finish_reason": reason, "message": {"content": content}}]}
        return httpx.Response(200, stream=httpx.ByteStream(json.dumps(body).encode()))

    state = SimpleNamespace(enabled={"cloud"}, cloud_transport=httpx.MockTransport(reply))
    with pytest.raises(HTTPException) as error:
        await send_document(state, "Only a synthetic question.", "fixture-key")
    assert error.value.headers["X-Agent-Error"] == code
    assert len(requests) == 1


async def test_cancel_backoff_never_starts_second_attempt(tmp_path):
    provider = FixtureProvider()
    provider.chat = AsyncMock(side_effect=InferenceError(Failure.RATE, temporary=True))
    entered = asyncio.Event()

    async def wait(_seconds):
        entered.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(turn(tmp_path, provider, sleep=wait))
    await asyncio.wait_for(entered.wait(), 1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert provider.chat.await_count == 1
