"""Independent Phase 7 cross-feature tests. All data lives in a disposable profile."""

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [
    str(ROOT / "llm-os/tests/smoke"),
    str(ROOT / "llm-os"),
    str(HERE.parent / "phase-7.14"),
]
from verify_phase3 import isolate


def test_shrinking_index(tmp_path):
    from phase2 import desktop
    from phase705 import button, fixture
    from phase706 import files
    from phase711 import api
    from playwright.sync_api import expect

    docs, app, calls = fixture(tmp_path)
    names = [f"{i} भरोसा " + "map-" * 12 + ".md" for i in range(9)]
    for i, name in enumerate(names):
        (docs / name).write_text(f"Atlas record {i}", encoding="utf8")
    with desktop(app) as p:
        api(p, app, "library/documents/index", {"paths": names})
        view = files(p)
        view.get_by_label("Search scope").select_option("index")
        button(view, "Next page").click()
        expect(view.get_by_title(names[-1], exact=True)).to_be_visible()
        # An independent authorized index refresh leaves the former last page empty.
        api(p, app, "library/documents/index", {"paths": names[:-1], "rebuild": True})
        button(view, "Refresh").click()
        expect(view.locator(".dir-name")).to_have_count(8)
        expect(view.get_by_text("No indexed documents.")).to_have_count(0)
        assert len(list(docs.iterdir())) == 9 and not calls


def test_repeated_delivery_and_deleted_target(tmp_path):
    from phase2 import create_app, desktop
    from phase705 import button
    from phase712 import center, refresh
    from playwright.sync_api import expect

    app = create_app(workspace=tmp_path)
    with desktop(app) as p:
        history = app.state.history
        cid = history.create("Independent review इतिहास")
        rid = history.begin(cid, "Synthetic receipt")
        history.finish(rid, "completed")

        def repeat_delivery(route):
            res = route.fetch()
            try:
                payload = res.json()
                items = payload["notices"]["items"]
                payload["notices"]["items"] = items + items
                route.fulfill(status=200, json=payload)
            finally:
                res.dispose()

        p.route("**/health?*", repeat_delivery)
        refresh(p)
        dlg = center(p)
        expect(dlg.locator("li")).to_have_count(1)
        history.change(cid)
        button(dlg, "Open task").click()
        expect(dlg.get_by_role("alert")).to_contain_text("Resource unavailable")
        p.keyboard.press("Escape")
        p.unroute("**/health?*")
        refresh(p)
        expect(center(p).locator("li")).to_have_count(1)


def test_two_independent_development_fixtures():
    from journeys import frontend

    # Both fixtures must be able to start on the same laptop.
    with frontend("development") as first:
        with frontend("development") as second:
            assert first.port != second.port and first.origin != second.origin
            from urllib.request import urlopen

            for fixture in (first, second):
                with urlopen(fixture.origin, timeout=3) as response:
                    assert response.status == 200
        with urlopen(first.origin, timeout=3) as response:
            assert response.status == 200


def test_snapshot_after_interrupted_finish_and_deletion(tmp_path):
    import sqlite3
    from contextlib import closing

    import pytest
    from nanobot.permissions.workspace import Workspace
    from nanobot.session.storage import ConflictError, History

    docs = tmp_path / "docs"
    docs.mkdir()
    note = docs / "क्षेत्र.md"
    note.write_text("Original survey", encoding="utf8")
    boundary = Workspace(docs)
    live = History(boundary, tmp_path / "live")
    backup = tmp_path / "snapshot"
    backup.mkdir()
    try:
        cid = live.create("Archive · परीक्षण")
        live.remember(cid, "Review survey", "project")
        for i in range(64):
            rid = live.begin(cid, f"Record {i}", f"request-{i}")
            live.finish(
                rid, "completed", [{"role": "assistant", "content": f"Answer {i}"}]
            )
        rid = live.begin(cid, "Last receipt", "final-request")
        with pytest.raises(KeyError):
            live.finish(
                rid, "completed", [{"role": "assistant", "content": "uncommitted"}, {}]
            )
        with live.tx() as db, closing(sqlite3.connect(backup / live.path.name)) as copy:
            db.backup(copy)
        live.change(cid)
        assert live.conversations() == []
    finally:
        live.close()
    restored = History(boundary, backup)
    try:
        archive = restored.export(cid)
        assert len(archive["messages"]) == 129
        assert archive["messages"][-1]["content"] == "Last receipt"
        assert archive["runs"][-1]["status"] == "interrupted"
        assert restored.list_memory(cid)[0]["body"] == "Review survey"
        with pytest.raises(ConflictError):
            restored.begin(cid, "Last receipt", "final-request")
        with restored.tx() as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert db.execute("PRAGMA foreign_key_check").fetchone() is None
    finally:
        restored.close()


def test_failed_reload_then_owner_handover(tmp_path):
    from phase2 import desktop
    from phase705 import button
    from phase710 import configured
    from phase712 import repair
    from session_handover import client, observe_expiry

    app, _, inventory = configured(tmp_path)
    with desktop(app) as a, client(a, app) as first:
        original = first.get("/config").headers["etag"]
        button(a, "Settings").click()
        a.get_by_label("Temperature", exact=True).fill("0.7")
        button(a, "Save").click()
        from playwright.sync_api import expect

        expect(a.get_by_text("Saved settings awaiting runtime reload.")).to_be_visible()
        assert (
            first.post("/config/reload", headers={"If-Match": original}).status_code
            == 409
        )
        with a.context.new_page() as b:
            b.goto(a.url)
            repair(b, app)
            observe_expiry(a)
            assert first.get("/config").status_code == 401
            with client(b, app) as owner:
                assert owner.post("/config/reload").is_success
                assert (
                    owner.get("/settings/status").json()["effective"]["temperature"]
                    == 0.7
                )
    assert not inventory


def test_concurrent_receipt_during_document_navigation(tmp_path):
    import asyncio
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from uuid import uuid4

    from nanobot.providers.base import LLMResponse
    from phase2 import desktop
    from phase705 import button, fixture
    from session_handover import client, terminal

    docs, app, _ = fixture(tmp_path)
    path = docs / "survey.md"
    path.write_text("Initial survey", encoding="utf8")
    started, release = Event(), Event()
    calls = []

    async def delayed(messages, **kwargs):
        calls.append(messages[-1]["content"])
        started.set()
        while not release.is_set():
            await asyncio.sleep(0.01)
        return LLMResponse("Synthetic response")

    app.state.local_provider.chat = delayed
    with desktop(app) as page, client(page, app) as owner:
        cid = app.state.history.create("Results")
        route = "/conversations/" + cid + "/runs"
        body = {"client_id": str(uuid4()), "prompt": "Check field schedule"}
        try:
            with ThreadPoolExecutor(2) as pool:
                futures = [pool.submit(owner.post, route, json=body) for _ in range(2)]
                ids = [
                    request.result().raise_for_status().json()["id"]
                    for request in futures
                ]
            assert ids[0] == ids[1] and started.wait(3)
            for label in ("Files", "Tasks", "Assistant"):
                button(page, label).click()
            path.write_text("Revised survey", encoding="utf8")
            preview = "/workspace/files/read"
            assert (
                "Revised survey"
                in owner.get(preview, params={"path": path.name, "preview": True}).text
            )
            path.unlink()
            assert (
                owner.get(
                    preview, params={"path": path.name, "preview": True}
                ).status_code
                == 404
            )
            owner.post("/runs/" + ids[0] + "/cancel").raise_for_status()
        finally:
            release.set()
        assert terminal(owner, ids[0])["status"] == "cancelled"
        assert owner.post(route, json=body).raise_for_status().json()["id"] == ids[0]
        assert len(calls) == 1 and len(app.state.history.export(cid)["runs"]) == 1


def test_transport_drain_reaches_application_shutdown(tmp_path, monkeypatch):
    import asyncio
    from threading import Event

    from phase2 import create_app, serve

    # Exercise the observed state after the last HTTP request has already drained.
    # Release the simulated OS wait on test failure as well as on success.
    original = asyncio.Server.wait_closed
    reached, release, exited = Event(), Event(), Event()

    async def held_transport(server):
        await original(server)
        reached.set()
        try:
            while not release.is_set():
                await asyncio.sleep(0.01)
        finally:
            exited.set()

    monkeypatch.setattr(asyncio.Server, "wait_closed", held_transport)
    workspace = tmp_path / "documents"
    workspace.mkdir()
    app = create_app(workspace=workspace, history_directory=tmp_path / "synthetic-store")
    try:
        with serve(app):
            app.state.history.create("Committed before shutdown")
    finally:
        release.set()
        if reached.is_set():
            assert exited.wait(2)
    assert reached.is_set()
    assert app.state.history.lease is None
    assert not app.state.runs.jobs and not app.state.history.active_transactions


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="phase7-independent-") as temp:
        isolate(Path(temp), True)
        import pytest

        class Reverse:
            def pytest_collection_modifyitems(self, items):
                items.reverse()

        args = [
            str(Path(__file__).resolve()),
            "-p",
            "no:cacheprovider",
            "-q",
            "--tb=short",
        ]
        sys.exit(
            pytest.main(args, plugins=[Reverse()] if "--reverse" in sys.argv else [])
        )
