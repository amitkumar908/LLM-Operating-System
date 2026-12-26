"""Prespecified synthetic reliability expectations, separate from the frozen pilot."""
import asyncio
import os
from unittest.mock import AsyncMock

import pytest
from phase2_support import FixtureProvider
from test_phase4_inference import read, turn

from nanobot.agent.inference import Usage
from nanobot.config.schema import ExecutionLimits
from nanobot.providers.base import LLMResponse, ToolCallRequest
from nanobot.providers.errors import Failure, InferenceError


def calls(*proposals):
    return LLMResponse(None, list(proposals), "tool_calls")


def model(*responses):
    provider = FixtureProvider()
    provider.chat = AsyncMock(side_effect=responses)
    return provider


async def test_equivalent_reads_keep_both_ids_and_close_tools(tmp_path):
    (tmp_path / "signal.txt").write_text("The marker is violet.")
    usage = Usage()
    provider = model(calls(read("one", path="signal.txt"), read("two", path="./signal.txt")), LLMResponse("Violet."))
    answer, _, history = await turn(tmp_path, provider, "Summarize signal.txt.", usage=usage)
    observations = [(m["tool_call_id"], m["content"]) for m in history if m["role"] == "tool"]
    assert observations[0] == ("one", "The marker is violet.")
    assert observations[1][0] == "two" and "unchanged" in observations[1][1]
    assert usage.reused_reads == 1 and answer == "Violet."
    assert provider.chat.await_args.kwargs["tools"] == []


@pytest.mark.parametrize("edit", ["change", "replace", "remove"])
async def test_refresh_rechecks_file_and_permission(tmp_path, edit):
    path = tmp_path / "signal.txt"
    path.write_text("plum")
    usage = Usage()
    count = 0

    async def respond(**request):
        nonlocal count
        count += 1
        if count == 1:
            return calls(read("first", path=path.name))
        if count == 2:
            if edit == "replace":
                path.rename(tmp_path / "former.txt")
            if edit == "remove":
                path.unlink()
            else:
                path.write_text("mint")
            return calls(read("second", path=path.name))
        return LLMResponse(request["messages"][-1]["content"])

    provider = FixtureProvider()
    provider.chat = respond
    if edit == "remove":
        with pytest.raises(InferenceError) as exc:
            await turn(tmp_path, provider, "Read signal.txt twice.", usage=usage)
        assert exc.value.code == Failure.TOOL
    else:
        assert (await turn(tmp_path, provider, "Read signal.txt twice.", usage=usage))[0] == "mint"
    assert usage.reused_reads == 0


def test_inventory_recognizes_sentence_punctuation_and_distinct_filenames():
    from nanobot.agent.evidence import TurnEvidence

    evidence = TurnEvidence("List all the files here.", ["list_dir"])
    evidence.listings["."] = "red.txt\ninfrared.txt"
    complete = "Files are red.txt and infrared.txt."
    assert evidence.render(complete) == "Directory listing (.)\nred.txt\ninfrared.txt"
    assert "Directory listing" in evidence.render("Only infrared.txt.")


async def test_inventory_is_rendered_from_observation(tmp_path):
    (tmp_path / "signal.txt").write_text("violet")
    (tmp_path / "jetty.txt").write_text("Friday")
    provider = model(calls(ToolCallRequest("a", "list_dir", {"path": "."}), read("b", path="signal.txt")),
                     LLMResponse("The marker is violet."))
    answer, _, _ = await turn(tmp_path, provider, "Along with the names in this directory, summarize signal.txt.")
    assert all(value in answer for value in ("violet", "signal.txt", "jetty.txt"))
    assert provider.chat.await_count == 2
    context = provider.chat.await_args.kwargs["messages"]
    assert context[-1]["role"] == "tool" and context[-1]["tool_call_id"] == "b"
    assert '"path":"signal.txt"' in context[-1]["content"] and '"tool":"list_dir"' in context[-1]["content"]


@pytest.mark.parametrize("finish", [True, False])
async def test_comparison_requires_both_resources(tmp_path, finish):
    for folder, value in (("north", "Tuesday"), ("south", "Friday")):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "shift.txt").write_text(value)
    usage = Usage()
    events = [calls(read("a", path="north/shift.txt")), LLMResponse("Tuesday.")]
    if finish:
        events += [calls(read("b", path="south/shift.txt")), LLMResponse("North is Tuesday, south is Friday.")]
    else:
        events += [LLMResponse("Everything is Tuesday.")]
    answer, _, _ = await turn(tmp_path, model(*events), "Compare north/shift.txt versus south/shift.txt.", usage=usage)
    assert usage.synthesis_repairs == 1
    if finish:
        assert "Friday" in answer and "Tuesday" in answer
    else:
        assert "Partial" in answer and "south/shift.txt" in answer and "Everything" not in answer


async def test_complete_sources_but_incomplete_comparison_gets_one_synthesis(tmp_path):
    for name, value in (("north.txt", "Tuesday"), ("south.txt", "Friday")):
        (tmp_path / name).write_text(value)
    usage = Usage()
    provider = model(calls(read("a", path="north.txt"), read("b", path="south.txt")), LLMResponse("Tuesday"),
                     LLMResponse("Tuesday"))
    answer, _, _ = await turn(tmp_path, provider, "Compare north.txt versus south.txt.", usage=usage)
    assert "Partial" in answer and "south.txt" in answer
    assert usage.calls == 3 and usage.synthesis_repairs == 1 and usage.tools == 2


async def test_truncated_evidence_is_not_reused(tmp_path):
    (tmp_path / "signal.txt").write_text("violet " * 50)
    usage = Usage()
    provider = model(calls(read("a", path="signal.txt"), read("b", path="signal.txt")), LLMResponse("violet"))
    _, _, history = await turn(tmp_path, provider, "Summarize signal.txt.", usage=usage,
                               limits=ExecutionLimits(observation_chars=32))
    assert usage.reused_reads == 0
    assert all("truncated" in m["content"] for m in history if m["role"] == "tool")


async def test_continuing_to_call_after_synthesis_is_bounded(tmp_path):
    (tmp_path / "signal.txt").write_text("violet")
    usage = Usage()
    provider = model(calls(read("a", path="signal.txt")), calls(read("b", path="signal.txt")))
    assert "Partial" in (await turn(tmp_path, provider, "Read signal.txt.", usage=usage))[0]
    assert usage.calls == 2 and usage.tools == 1


async def test_file_replaced_by_restricted_link_fails_closed(tmp_path):
    first = tmp_path / "marker.txt"
    first.write_text("violet")
    other = tmp_path / "replacement.txt"
    other.write_text("different")
    usage = Usage()
    step = 0

    async def respond(**request):
        nonlocal step
        step += 1
        if step == 2:
            first.unlink()
            os.link(other, first)
        return calls(read(str(step), path="marker.txt"))

    provider = FixtureProvider()
    provider.chat = respond
    with pytest.raises(InferenceError) as exc:
        await turn(tmp_path, provider, "Read marker.txt twice.", usage=usage)
    assert exc.value.code == Failure.DENIED and usage.reused_reads == 0


@pytest.mark.skipif(os.name != "nt", reason="Windows sharing and deferred write timestamps")
def test_concurrent_writer_disables_read_receipts(tmp_path):
    from nanobot.permissions.workspace import Workspace

    path = tmp_path / "changing.txt"
    path.write_bytes(b"blue")
    boundary, receipts = Workspace(tmp_path), {}
    assert boundary.read(path.name, 64, observed=receipts, complete_limit=64) == b"blue"
    with path.open("r+b") as writer:
        writer.write(b"rose")
        writer.flush()
        assert boundary.read(path.name, 64, observed=receipts, complete_limit=64) == b"rose"
        assert not receipts


async def test_unexpected_side_effect_in_final_round_is_denied(tmp_path):
    path = tmp_path / "marker.txt"
    path.write_text("preserve")
    provider = model(calls(read("one", path=path.name)), calls(ToolCallRequest("two", "delete_file", {"path": path.name})))
    usage = Usage()
    with pytest.raises(InferenceError) as exc:
        await turn(tmp_path, provider, "Read marker.txt.", usage=usage)
    assert exc.value.code == Failure.DENIED and usage.tools == 1 and path.read_text() == "preserve"


async def test_identical_path_in_two_runs_never_shares_receipts(tmp_path):
    for folder, word in (("first", "blue"), ("second", "lime")):
        root = tmp_path / folder
        root.mkdir()
        (root / "signal.txt").write_text(word)
        usage = Usage()
        provider = model(calls(read("shared", path="signal.txt")), LLMResponse(word))
        answer, _, history = await turn(root, provider, "Read signal.txt.", usage=usage)
        assert answer == word and usage.reused_reads == 0
        assert [m["content"] for m in history if m["role"] == "tool"] == [word]


async def test_independent_cancel_and_no_tool_turn(tmp_path):
    provider = model(LLMResponse("Hello."))
    assert (await turn(tmp_path, provider, "Good morning."))[0] == "Hello."
    assert provider.chat.await_count == 1 and provider.chat.await_args.kwargs["tools"] == []
    provider.chat = AsyncMock(side_effect=asyncio.CancelledError)
    with pytest.raises(asyncio.CancelledError):
        await turn(tmp_path, provider, "Read signal.txt.")


async def test_partial_missing_read_keeps_typed_error_and_discloses_no_content(tmp_path):
    from phase2_support import client_for

    from nanobot.api.application import create_app

    (tmp_path / "north.txt").write_text("Synthetic witness")
    provider = model(calls(read("a", path="north.txt"), read("b", path="absent.txt")))
    async with client_for(create_app(workspace=tmp_path, local_provider=provider)) as client:
        response = await client.post("/execute", json={"prompt": "Compare north.txt versus absent.txt."})
    assert response.status_code == 422 and response.headers["x-agent-error"] == "tool_failed"
    assert "Partial result" in response.json()["detail"] and "file read" in response.json()["detail"]
    assert "Synthetic witness" not in response.text and "absent.txt" not in response.text


async def test_summary_and_pending_item_share_one_source(tmp_path):
    (tmp_path / "orchard.md").write_text("Kiln due Tuesday. Calibration pending.")
    usage = Usage()
    provider = model(calls(read("a", path="orchard.md")), LLMResponse("Kiln due Tuesday. Calibration pending."))
    answer, _, _ = await turn(tmp_path, provider, "Summarize orchard.md. Identify the pending task.", usage=usage)
    assert "Tuesday" in answer and "Calibration" in answer and usage.tools == 1
