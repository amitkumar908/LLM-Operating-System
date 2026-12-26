"""General scope and source provenance regressions with local, synthetic files."""
import pytest
from test_phase4_inference import read, turn
from test_phase41_reliability import calls, model

from nanobot.agent.evidence import TurnEvidence
from nanobot.agent.tool_router import requests
from nanobot.providers.base import LLMResponse, ToolCallRequest


@pytest.mark.parametrize(("prompt", "tools", "paths"), [
    ("Find plume.md, then give me a summary.", {"list_dir", "read_file"}, ["plume.md"]),
    ("Does relay.md mention a spare valve?", {"read_file"}, ["relay.md"]),
    ("The pin count should be in board/pins.csv. Is it there?", {"read_file"}, ["board/pins.csv"]),
    ("Get the count from bay.csv.", {"read_file"}, ["bay.csv"]),
    ("Which filename sounds better, wing.md?", set(), []),
    ("Do not locate bay.csv and read it.", set(), []),
    ("Locate shell.txt. Do not read it.", {"list_dir"}, []),
    ("Find the maintenance note here, then summarize it.", {"list_dir", "read_file"}, []),
])
def test_requests_across_positive_clauses(prompt, tools, paths):
    selected, named, _ = requests(prompt)
    assert (selected, named) == (tools, paths)


@pytest.mark.parametrize(("prompt", "target", "wrong"), [
    ("Give the directory listing and extract the rating from yarn.txt.", ".", "listing"),
    ('List the files under "client notes" and open yarn.txt.', "client notes", "."),
    ("List the entries in batches/ and read batches/yarn.txt.", "batches", "."),
    ("List this folder and read card.txt.", ".", "card.txt"),
])
def test_only_requested_directories(prompt, target, wrong):
    evidence = TurnEvidence(prompt, requests(prompt)[0])
    assert evidence.permits_target(ToolCallRequest("x", "list_dir", {"path": target}))
    assert not evidence.permits_target(ToolCallRequest("y", "list_dir", {"path": wrong}))


async def test_combined_batch_and_false_attribution(tmp_path):
    (tmp_path / "cord.txt").write_text("Gauge is seven.")
    (tmp_path / "rim.txt").write_text("Private synthetic contents")
    provider = model(calls(ToolCallRequest("list", "list_dir", {"path": "."}), read("r", path="cord.txt")),
                     LLMResponse("According to rim.txt the gauge is three."))
    answer, used, _ = await turn(tmp_path, provider, "Return the directory inventory and the gauge from cord.txt.")
    assert used == ["list_dir", "read_file"]
    assert "cord.txt\n> Gauge is seven." in answer and "Directory listing" in answer
    assert "three" not in answer and "Private synthetic" not in answer
    assert "rim.txt" in answer.split("Directory listing")[1]


@pytest.mark.parametrize("false", ["Birch is red.", "The answer is in imaginary.pdf.", "Sources: [1]"])
async def test_unread_and_unverifiable_references(tmp_path, false):
    (tmp_path / "alder.md").write_text("Alder is green.")
    provider = model(calls(read(path="alder.md")), LLMResponse(false))
    answer, _, _ = await turn(tmp_path, provider, "Read alder.md, not birch.md.")
    assert false not in answer and "> Alder is green." in answer


async def test_crossed_read_sources_use_original_associations(tmp_path):
    for name, value in (("near.txt", "Nine"), ("far.txt", "Ten")):
        (tmp_path / name).write_text(value)
    provider = model(calls(read("a", path="near.txt"), read("b", path="far.txt")),
                     LLMResponse("near.txt says Ten and far.txt says Nine."))
    answer, _, _ = await turn(tmp_path, provider, "Compare near.txt and far.txt.")
    assert "near.txt\n> Nine" in answer and "far.txt\n> Ten" in answer


def test_listed_but_explicitly_excluded_document_cannot_be_opened():
    evidence = TurnEvidence("Find the report here and quote it. Do not read vault.md.", ["read_file", "list_dir"])
    evidence.observe(ToolCallRequest("d", "list_dir", {"path": "."}), "vault.md\npublic.md", True, False)
    assert not evidence.permits_target(read(path="vault.md"))
    assert not evidence.permits_target(read(path="public.md"))


def test_unique_listed_stem_can_satisfy_indirect_request():
    evidence = TurnEvidence("Find the comets report here, then summarize it.", ["read_file", "list_dir"])
    listing = ToolCallRequest("ls", "list_dir", {"path": "."})
    evidence.observe(listing, "comets.md\nother.md", True, False)
    assert evidence.permits_target(read(path="comets.md"))
    evidence.observe(listing, "comets.md\ncomets.txt", True, False)
    assert not evidence.permits_target(read(path="comets.md"))
