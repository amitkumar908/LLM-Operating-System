"""Verify a single owner's handover with two real pages and disposable backend profiles."""

import argparse
import asyncio
import json
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4

import httpx
from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from journeys import (
    Host,
    button,
    choose,
    configured,
    create_app,
    current,
    fixture,
    frontend,
    isolate,
    local_browser,
    message,
    new_chat,
    repair,
    visit,
)
from nanobot.providers.base import LLMResponse


def client(page, app):
    # A protocol observer for this fixture's own pairing. No credential is injected into a tab.
    origin = page.url.rstrip("/")
    return httpx.Client(
        base_url=origin,
        trust_env=False,
        headers={
            "Origin": origin,
            "Authorization": "Bearer " + app.state.sessions.token,
        },
    )


def observe_expiry(page):
    page.evaluate("window.dispatchEvent(new Event('online'))")
    expect(page.get_by_label("Pairing code")).to_be_visible()
    expect(page.get_by_label("Conversation", exact=True)).to_have_count(0)
    expect(page.get_by_label("Message", exact=True)).to_have_count(0)


def terminal(owner, rid):
    deadline = time.monotonic() + 6
    while time.monotonic() < deadline:
        reply = owner.get("/runs/" + rid)
        reply.raise_for_status()
        row = reply.json()
        if row["status"] in {"failed", "completed", "cancelled", "interrupted"}:
            return row
        time.sleep(0.04)
    raise AssertionError("Durable task did not reach a terminal state")


def revision_check(folder, host, a, b, provider):
    app, path, _ = configured(folder)
    app.state.provider_factory = lambda _: provider
    visit(host, a, app)
    button(a, "Settings").click()
    expect(a.get_by_label("Temperature", exact=True)).to_have_value("0.5")
    with client(a, app) as old:
        revision = old.get("/config").headers["etag"]
        before = path.read_bytes()
        b.goto(a.url)
        repair(b, app)
        response = old.put(
            "/config",
            headers={"If-Match": revision},
            json={"patch": {"agents": {"defaults": {"temperature": 0.2}}}},
        )
        assert response.status_code == 401
        assert (
            old.post("/config/reload", headers={"If-Match": revision}).status_code
            == 401
        )
        with client(b, app) as owner:
            assert owner.get("/config").headers["etag"] == revision
        assert path.read_bytes() == before
        observe_expiry(a)
    host.stop()


def evidence_handover(folder, host, a, b):
    from phase706 import actions, files, index

    docs, app, calls = fixture(folder)
    (docs / "plan.md").write_text(
        "The Atlas audit deadline is Friday.", encoding="utf8"
    )
    visit(host, a, app)
    new_chat(a, "Evidence handover")
    cid = current(a)
    view = files(a)
    index(view, "plan.md")
    button(actions(view, "plan.md"), "Ask AI").click()
    message(a, "What is the Atlas audit deadline?")
    entry = a.get_by_label("Message", exact=True)
    entry.fill("Unsent handover draft")
    a.locator(".run-details .citation-link").first.click()
    expect(a.locator(".source-excerpt")).to_contain_text("Friday")
    before = len(calls)
    b.goto(a.url)
    repair(b, app)
    observe_expiry(a)
    expect(a.locator(".source-excerpt")).to_have_count(0)
    repair(a, app)
    choose(a, cid)
    expect(entry).to_have_value("")
    expect(a.locator(".source-excerpt")).to_have_count(0)
    assert len(calls) == before
    observe_expiry(b)
    host.stop()


def run(fixture_server, folder, a, b):
    rows = {}

    def record(number, observation):
        assert number not in rows
        rows[number] = observation

    # Seed a genuinely separate local workspace at the same origin.
    host = Host(fixture_server)
    with ExitStack() as handles:
        handles.callback(host.stop)
        _, base, _ = fixture(folder)
        provider = base.state.local_provider
        started = threading.Event()
        release = threading.Event()
        calls = []

        async def answer(messages, **options):
            prompt = messages[-1]["content"]
            calls.append(prompt)
            if prompt == "Wait for handover":
                started.set()
                while not release.is_set():
                    await asyncio.sleep(0.02)
            return LLMResponse("Acknowledged.")

        provider.chat = answer
        foreign_id = str(uuid4())
        foreign = create_app(rehearsal=True, rehearsal_id=foreign_id)
        visit(host, a, foreign)
        new_chat(a, "Separate rehearsal")
        foreign_chat = current(a)
        other_file = foreign.state.workspace / "foreign.txt"
        other_file.write_bytes(b"separate workspace")
        host.stop()

        rehearsal_id = str(uuid4())

        def application():
            return create_app(
                rehearsal=True, rehearsal_id=rehearsal_id, local_provider=provider
            )

        app = application()
        visit(host, a, app)
        old = handles.enter_context(client(a, app))
        assert old.get("/health").is_success
        record(
            1,
            "Tab A paired through the terminal-code form and its protected health read succeeded.",
        )
        target = app.state.workspace / "review.txt"
        target.write_bytes(b"Synthetic review marker")
        assert "review.txt" in old.get("/workspace/files").text
        assert old.get("/library/conversations/" + foreign_chat).status_code == 404
        record(
            2,
            "A listed its own file and could not open the separate workspace conversation.",
        )
        new_chat(a, "Authorized handover")
        cid = current(a)
        library = "/library/conversations/" + cid
        runs = "/conversations/" + cid + "/runs"
        assert old.get(library).json()["title"] == "Authorized handover"
        record(
            3,
            "A created the saved conversation through Assistant and read its persisted title.",
        )
        mem = {"body": "Synthetic retained note", "category": "fact"}
        assert old.post(library + "/memory", json=mem).status_code == 201
        assert old.post(
            "/library/documents/index", json={"paths": [target.name]}
        ).is_success
        proposal = old.post(
            "/actions",
            json={
                "operation": "edit",
                "target": target.name,
                "content": "replacement",
                "origin": cid,
            },
        )
        proposal.raise_for_status()
        preview = proposal.json()
        decision = "/actions/" + preview["run"] + "/approve"
        receipt = {"approval": preview["approval"]}
        assert old.get("/runs/" + preview["run"] + "/approval").is_success
        with a.expect_request(
            lambda q: q.method == "POST" and q.url.endswith(runs)
        ) as submitted:
            message(a, "Wait for handover", "running")
        original = submitted.value.post_data_json
        assert started.wait(2)
        active = old.get(runs).json()[0]["id"]
        queued_body = {"client_id": str(uuid4()), "prompt": "Queued fixture"}
        queued = old.post(runs, json=queued_body).json()
        assert queued["status"] == "queued"
        record(
            4,
            "A started one provider call in the UI and a second accepted job waited in the queue.",
        )
        b.goto(a.url)
        expect(b.get_by_label("Pairing code")).to_be_visible()
        record(
            5,
            "A fresh page in the same browser context showed pairing before any second pairing.",
        )
        assert (
            b.evaluate("async()=> (await fetch('/library/conversations')).status")
            == 401
        )
        assert old.get(library).is_success
        record(6, "Unauthenticated B received HTTP 401 while A still had access.")
        repair(b, app)
        owner = handles.enter_context(client(b, app))
        record(7, "B completed the one-use pairing form.")
        assert owner.get(library).json()["id"] == cid
        record(8, "B's new session read the authorized conversation.")
        assert old.get(library).status_code == 401
        record(
            9,
            "A's previously valid credential received HTTP 401 on that same conversation.",
        )
        assert (
            old.post(
                runs, json={"client_id": str(uuid4()), "prompt": "Revoked submission"}
            ).status_code
            == 401
        )
        record(10, "A's new submission received HTTP 401 and created no run.")
        assert old.post(decision, json=receipt).status_code == 401
        record(
            11, "A's decision on its formerly pending file preview received HTTP 401."
        )
        assert (
            old.post(
                library + "/memory", json={"body": "Revoked note", "category": "fact"}
            ).status_code
            == 401
        )
        assert [m["body"] for m in owner.get(library + "/memory").json()] == [
            mem["body"]
        ]
        record(
            13,
            "Revoked memory creation returned HTTP 401 and the retained note stayed unchanged.",
        )
        for path in (
            "/workspace/files",
            "/workspace/files/read?path=review.txt",
            "/library/documents/index",
        ):
            assert old.get(path).status_code == 401
        record(
            14,
            "Directory, file body and index reads with A's retired credential each returned HTTP 401.",
        )
        observe_expiry(a)
        expect(a.get_by_text("Authorized handover", exact=True)).to_have_count(0)
        record(
            15,
            "A returned to pairing and removed its conversation selector, title and composer.",
        )
        choose(b, cid)
        assert current(b) == cid and owner.get("/runs/" + active).json()["id"] == active
        record(
            16,
            "B reopened the original conversation and retrieved the existing task by ID.",
        )
        assert calls == ["Wait for handover"]
        release.set()
        for rid in (active, queued["id"]):
            row = terminal(owner, rid)
            assert (row["status"], row["error"], row["response"]) == (
                "failed",
                "permission_denied",
                None,
            ), (row["status"], row["error"])
        record(
            17,
            "After release the active and queued jobs both failed with permission_denied. No late answer committed and the queued provider call never started.",
        )
        assert calls == ["Wait for handover"] and len(owner.get(runs).json()) == 2
        record(
            18,
            "Reopening the conversation preserved two original IDs and one provider invocation.",
        )
        duplicate = owner.post(runs, json=original)
        assert duplicate.status_code == 200 and duplicate.json()["id"] == active
        assert (
            owner.post(
                runs, json={**original, "prompt": "Different payload"}
            ).status_code
            == 409
        )
        record(
            19,
            "The current owner replayed the retained key to the same terminal receipt. A changed payload returned HTTP 409.",
        )
        assert owner.post(decision, json=receipt).status_code == 409
        assert owner.get("/runs/" + preview["run"] + "/approval").status_code == 404
        resolution = owner.get("/runs/" + preview["run"]).json()
        assert (resolution["status"], resolution["error"]) == (
            "cancelled",
            "session_replaced",
        )
        assert target.read_bytes() == b"Synthetic review marker"
        record(
            20,
            "B could read the cancelled decision record. The old approval returned HTTP 409 and had no byte effect.",
        )

        data = {"client_id": str(uuid4()), "prompt": "One current-owner turn"}
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda _: owner.post(runs, json=data), range(2)))
        assert all(r.is_success for r in replies)
        ids = {r.json()["id"] for r in replies}
        assert len(ids) == 1 and terminal(owner, ids.pop())["status"] == "completed"
        record(
            23,
            "Two concurrent matching current-owner submissions returned the same run ID and one completed turn.",
        )
        app.state.sessions.until = 0
        observe_expiry(b)
        assert owner.get(library).status_code == 401
        b.reload()
        expect(b.get_by_label("Pairing code")).to_be_visible()
        assert (
            b.evaluate("async()=> (await fetch('/library/conversations')).status")
            == 401
        )
        record(
            21,
            "Expired credential returned 401. Reloading B with browser storage intact still required pairing.",
        )
        repair(b, app)
        pre_restart = handles.enter_context(client(b, app))
        assert pre_restart.get(library).is_success
        host.stop()
        app = application()
        host.start(app)
        assert pre_restart.get(library).status_code == 401
        observe_expiry(b)
        repair(b, app)
        choose(b, cid)
        restored = handles.enter_context(client(b, app))
        assert len(restored.get(runs).json()) == 3
        record(
            22,
            "A valid pre-restart session received 401 after restart. Fresh pairing restored the same three conversation runs.",
        )
        assert restored.get("/library/conversations/" + foreign_chat).status_code == 404
        assert "foreign.txt" not in restored.get("/workspace/files").text
        assert other_file.read_bytes() == b"separate workspace"
        assert (
            "review.txt" in restored.get("/library/documents/index?details=true").text
        )
        assert [m["body"] for m in restored.get(library + "/memory").json()] == [
            mem["body"]
        ]
        record(
            24,
            "A and the freshly paired owner could not read the unrelated workspace conversation. Its marker stayed separate. Authorized index and memory survived restart.",
        )
        with app.state.history.tx() as db:
            assert db.execute("SELECT count(*) FROM file_intent").fetchone()[0] == 0
            assert (
                db.execute(
                    "SELECT count(*) FROM run_event WHERE kind='tool_started'"
                ).fetchone()[0]
                == 0
            )
            assert (
                db.execute(
                    "SELECT count(*) FROM message WHERE role='assistant'"
                ).fetchone()[0]
                == 1
            )
        assert calls == ["Wait for handover", "One current-owner turn"]
        assert target.read_bytes() == b"Synthetic review marker"
        record(
            25,
            "SQLite contained one assistant message, no tool-start events and no file intents. Exactly two provider invocations occurred and the file retained its original bytes.",
        )
        host.stop()
        settings = folder / "settings"
        settings.mkdir()
        revision_check(settings, host, a, b, provider)
        record(
            12,
            "In configured mode A's PUT and reload both returned 401. B read the same revision and the synthetic configuration bytes were unchanged.",
        )
        evidence_folder = folder / "evidence"
        evidence_folder.mkdir()
        evidence_handover(evidence_folder, host, a, b)
        rows[15] += (
            " A separate open source panel disappeared on revocation. Re-pairing restored neither the panel nor a private draft and made no new provider call."
        )
    assert set(rows) == set(range(1, 26))
    return {f"G{n:02}": rows[n] for n in sorted(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["production", "development"])
    mode = parser.parse_args().mode
    with tempfile.TemporaryDirectory(prefix="p714-handover-") as directory:
        root = Path(directory)
        isolate(root / "profile", True)
        with (
            frontend(mode) as fixture_server,
            sync_playwright() as pw,
            local_browser(pw) as browser,
            browser.new_context(service_workers="block") as ctx,
        ):
            errors = []
            ctx.on("page", lambda p: p.on("pageerror", lambda e: errors.append(str(e))))
            rows = run(fixture_server, root, ctx.new_page(), ctx.new_page())
            assert not errors, errors
    (HERE / (mode + "-handover.json")).write_text(
        json.dumps(rows, indent=2) + "\n", encoding="utf8"
    )
    print(mode, len(rows), "handover checks passed")


if __name__ == "__main__":
    main()
