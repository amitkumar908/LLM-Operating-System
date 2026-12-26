"""Intent, evidence repair and scope checks on disposable documents."""
import pytest
from test_phase4_inference import read, turn
from test_phase41_reliability import calls, model

from nanobot.agent.inference import Usage
from nanobot.agent.tool_router import intents
from nanobot.providers.base import LLMResponse, ToolCallRequest
from nanobot.providers.errors import Failure, InferenceError


@pytest.mark.parametrize("prompt", [
    "A filename such as clover.md", "Create clover.md", "Don't read clover.md",
    "Open either red.txt or blue.txt", "clover.md", "How to read clover.md?",
    "clover.md mat padhna", "For example, open clover.md",
    "Do not open alpha.md and read beta.md.", "Which filename sounds nicer, jade.md?",
    "alpha.md ko read mat karo", "For example, list this folder then read alpha.md.",
])
def test_reference_is_not_a_read_request(prompt):
    assert not intents(prompt)


def test_trailing_exclusion_is_never_a_source():
    from nanobot.agent.tool_router import requests

    assert requests("Read alpha.md, not beta.md.")[1] == ["alpha.md"]


async def test_skipped_named_read_repair(tmp_path):
    (tmp_path / "cloud.md").write_text("Sunset.")
    provider = model(LLMResponse("I do not know."), LLMResponse("Sunset."))
    usage = Usage()
    answer, used, history = await turn(tmp_path, provider, "Please read cloud.md.", usage=usage)
    assert used == ["read_file"] and answer == "Sunset." and usage.scheduled_tools == 1
    assert any(m["role"] == "tool" and m["content"] == "Sunset." for m in history)
    assert "missing requested observation" in provider.chat.await_args.kwargs["messages"][0]["content"]


async def test_skipped_locate_checked_against_observed_parent(tmp_path):
    (tmp_path / "box").mkdir()
    (tmp_path / "box/cloud.md").write_text("Sunset.")
    provider = model(calls(read(path="box/cloud.md")), LLMResponse("Sunset."), LLMResponse("Sunset."))
    answer, used, _ = await turn(tmp_path, provider, "Locate box/cloud.md and tell me what it says.")
    assert used == ["read_file", "list_dir"] and "box/cloud.md" in answer


async def test_unrequested_source_rejects_whole_batch(tmp_path):
    provider = model(calls(read("a", path="west.md"), read("b", path="east.md")))
    usage = Usage()
    with pytest.raises(InferenceError) as exc:
        await turn(tmp_path, provider, "Do not read east.md. Read west.md.", usage=usage)
    assert exc.value.code == Failure.TOOL and usage.tools == 0


async def test_guessed_directory_rejected_before_read(tmp_path):
    provider = model(calls(ToolCallRequest("a", "list_dir", {"path": "elsewhere"}), read("b", path="west.md")))
    usage = Usage()
    with pytest.raises(InferenceError):
        await turn(tmp_path, provider, "List this folder and read west.md.", usage=usage)
    assert usage.tools == 0


async def test_does_not_guess_unnamed_source(tmp_path):
    provider = model(calls(read(path="private.md")))
    with pytest.raises(InferenceError):
        await turn(tmp_path, provider, "Read the report.")
