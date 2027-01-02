"""Check failure boundaries, versioned retrieval and alternative publication primitives."""

import asyncio
import json
import os
import stat
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from trial import confirm, proposal
from verify_phase3 import isolate


def alternatives(folder):
    from nanobot.permissions.workspace import _kernel, _open_file, wintypes

    p = folder / "name.txt"
    p.write_bytes(b"B")
    incoming = folder / "incoming.txt"
    incoming.write_bytes(b"C")
    # A delete-sharing read handle permits an independent normal rename to the same name.
    h = _open_file(str(p), 0x80000000, 1 | 4, None, 3, 0, None)
    assert h != wintypes.HANDLE(-1).value
    try:
        try:
            incoming.replace(p)
            outcome = "published"
        except OSError as exc:
            outcome = exc.winerror
        if incoming.exists():
            p.rename(folder / "moved.txt")
            incoming.rename(p)
        renamed = p.read_bytes() == b"C"
    finally:
        _kernel.CloseHandle(wintypes.HANDLE(h))
    stage = folder / "restore-stage"
    stage.write_bytes(b"A")
    try:
        os.link(stage, p)
    except FileExistsError:
        pass
    assert p.read_bytes() == b"C" and stage.exists()
    parked = folder / "parked"
    p.rename(parked)
    absence = not p.exists()
    # A reader can observe this boundary even without a process crash.
    parked.rename(p)
    assert p.read_bytes() == b"C"
    return {
        "replace_over_delete_sharing_handle": outcome,
        "rename_allowed_while_delete_sharing_handle_open": renamed,
        "no_replace_create_preserved_existing_name": True,
        "park_then_create_exposed_absent_document": absence,
    }


async def checks(folder):
    from nanobot.api import actions
    from nanobot.api.application import create_app
    from phase2_support import client_for

    app = create_app(rehearsal=True)
    other = create_app(rehearsal=True)
    result = {}
    async with client_for(app) as c, client_for(other) as second:
        state = app.state
        f = state.workspace / "trial.md"
        f.write_bytes(b"original orchard")
        index = "/library/documents/index"
        search = "/library/documents/search"
        citation = "/library/documents/citation"

        async def hits(word):
            r = await c.post(search, json={"query": word})
            r.raise_for_status()
            return r.json()

        async def ref(s):
            return await c.get(citation, params={"reference": s})

        (await c.post(index, json={"paths": [f.name]})).raise_for_status()
        source = (await hits("orchard"))[0]["citation"]
        item = await proposal(
            c, operation="edit", target=f.name, content="revised bicycle", protect=True
        )
        assert not state.undo.records
        (await confirm(c, item, "reject")).raise_for_status()
        result["rejected_edit_empty"] = (
            not state.undo.records and f.read_bytes() == b"original orchard"
        )
        item = await proposal(
            c, operation="edit", target=f.name, content="revised bicycle", protect=True
        )
        with patch.object(
            state.undo, "prepare", side_effect=OSError("synthetic reservation failure")
        ):
            r = await confirm(c, item)
        result["reservation_failure"] = [
            r.status_code,
            not state.undo.records,
            f.read_bytes() == b"original orchard",
        ]
        assert result["reservation_failure"] == [503, True, True]
        item = await proposal(
            c, operation="edit", target=f.name, content="revised bicycle", protect=True
        )
        with state.history.tx(True) as db:
            db.execute(
                "CREATE TRIGGER stop_intent BEFORE INSERT ON file_intent BEGIN SELECT RAISE(ABORT,'fixture'); END"
            )
        r = await confirm(c, item)
        with state.history.tx(True) as db:
            db.execute("DROP TRIGGER stop_intent")
        result["db_intent_failure"] = [
            r.status_code,
            not state.undo.records,
            f.read_bytes() == b"original orchard",
        ]
        assert result["db_intent_failure"] == [503, True, True]
        item = await proposal(
            c, operation="edit", target=f.name, content="revised bicycle", protect=True
        )
        with patch.object(
            actions, "apply_file", side_effect=OSError("synthetic filesystem failure")
        ):
            r = await confirm(c, item)
        result["edit_publish_failure"] = [
            r.status_code,
            not state.undo.records,
            f.read_bytes() == b"original orchard",
        ]
        assert result["edit_publish_failure"] == [503, True, True]
        item = await proposal(
            c, operation="edit", target=f.name, content="revised bicycle", protect=True
        )
        (await confirm(c, item)).raise_for_status()
        result["stale_citation_http"] = (await ref(source)).status_code
        assert result["stale_citation_http"] == 404 and not await hits("orchard")
        (await c.post(index, json={"paths": [f.name]})).raise_for_status()
        revised = (await hits("bicycle"))[0]["citation"]
        assert revised != source and (await ref(revised)).is_success
        fields = {"operation": "restore", "target": f.name, "undo_of": item["run"]}
        (other.state.workspace / f.name).write_bytes(f.read_bytes())
        result["other_workspace"] = (
            await second.post("/actions", json=fields)
        ).status_code
        assert result["other_workspace"] == 409
        result["wrong_target"] = (
            await c.post("/actions", json={**fields, "target": "other.md"})
        ).status_code
        draft = await proposal(c, **fields)
        for _ in range(2):
            r = await c.get("/runs/" + draft["run"] + "/approval")
            assert r.is_success and f.read_bytes() == b"revised bicycle"
        r = await confirm(c, draft)
        assert r.is_error and (await ref(revised)).is_success
        feed = (
            await c.get("/health", params={"workspace": "true", "notices_after": 0})
        ).json()
        events = (await c.get("/runs/" + draft["run"] + "/events")).json()
        result["restore_run_events"] = [e["kind"] for e in events]
        assert result["restore_run_events"].count("uncertain") == 1
        result["feed_keys"] = list(feed)
        result["unprotected_create_refuses_restore_fields"] = (
            await c.post(
                "/actions",
                json={
                    "operation": "create",
                    "target": "sample.md",
                    "content": "x",
                    "undo_of": item["run"],
                },
            )
        ).status_code
        changed_mode = await proposal(c, **fields)
        mode = f.stat().st_mode
        try:
            f.chmod(stat.S_IREAD)
            permission_response = await confirm(c, changed_mode)
            result["permissions_changed"] = permission_response.status_code
            assert (
                permission_response.status_code == 409
                and f.read_bytes() == b"revised bicycle"
            )
        finally:
            f.chmod(mode)
        result["post_failure_citation_valid"] = True
        result["manual_recovery_original_source_valid"] = False
        forward = await proposal(
            c, operation="edit", target=f.name, content="original orchard"
        )
        (await confirm(c, forward)).raise_for_status()
        assert (await ref(revised)).status_code == 404
        (await c.post(index, json={"paths": [f.name]})).raise_for_status()
        hit = (await hits("orchard"))[0]
        assert hit["excerpt"] == "original orchard"
        result["manual_recovery_original_source_valid"] = (await ref(source)).is_success
    result["publication_alternatives"] = alternatives(folder)
    return result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="p9-boundaries-") as directory:
        root = Path(directory)
        isolate(root / "profile", False)
        result = asyncio.run(checks(root))
    (HERE / "boundaries.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
