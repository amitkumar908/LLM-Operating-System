"""Independent process, identity, citation, acknowledgement and disclosure checks."""

import asyncio
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BACK = ROOT / ".dist/phase-9.03/llm-os"
sys.path[:0] = [
    str(BACK),
    str(BACK / "tests"),
    str(BACK / "tests/smoke"),
    str(HERE),
    str(HERE.with_name("phase-9.01")),
]
from baseline import confirm, proposal
from feasibility import editor

sys.path[:0] = [str(BACK), str(BACK / "tests"), str(BACK / "tests/smoke")]
from verify_phase3 import isolate


async def run():
    from nanobot.api import transaction

    assert Path(transaction.__file__).is_relative_to(BACK)
    from nanobot.api.application import create_app
    from nanobot.session import run_store
    from phase2_support import FixtureProvider, client_for

    calls = []

    class Offline(FixtureProvider):
        async def chat(self, messages, **kwargs):
            calls.append(
                json.dumps([messages, kwargs.get("tools")], ensure_ascii=False)
            )
            return await super().chat(messages, **kwargs)

    app = create_app(rehearsal=True, local_provider=Offline())
    other = create_app(rehearsal=True)
    results = {"conflicts": {}}
    async with client_for(app) as c, client_for(other) as c2:
        state = app.state
        path = state.workspace / "review.md"

        async def protected(original, edited="edited bicycle"):
            path.write_bytes(original)
            item = await proposal(
                c, operation="edit", target=path.name, content=edited, protect=True
            )
            (await confirm(c, item)).raise_for_status()
            return item

        def body(src):
            return {"operation": "restore", "target": path.name, "undo_of": src["run"]}

        for mode in ("ordinary", "replace"):
            for boundary in (
                "preview",
                "waiting",
                "db_intent",
                "validated",
                "written",
                "before_commit",
                "after_commit",
                "final_record",
            ):
                src = await protected(b"independent original")
                saved = {}

                def trigger(stage, boundary=boundary, saved=saved, mode=mode):
                    if stage == boundary:
                        saved["result"] = editor(path, mode)

                trigger("preview")
                draft = await c.post("/actions", json=body(src))
                if draft.is_success:
                    trigger("waiting")
                    native = transaction.transact
                    reconcile = run_store.reconcile

                    def publication(
                        p,
                        version,
                        data,
                        checkpoint,
                        verify,
                        native=native,
                        trigger=trigger,
                    ):
                        trigger("db_intent")

                        def checked(stage):
                            trigger(stage)
                            checkpoint(stage)

                        return native(p, version, data, checked, verify)

                    def final_check(ws, intent, reconcile=reconcile, trigger=trigger):
                        trigger("final_record")
                        return reconcile(ws, intent)

                    with (
                        patch.object(transaction, "transact", publication),
                        patch.object(run_store, "reconcile", final_check),
                    ):
                        reply = await confirm(c, draft.json())
                    status = (await c.get("/runs/" + draft.json()["run"])).json()[
                        "status"
                    ]
                else:
                    reply = draft
                    status = "no approval"
                expected = (
                    b"newer independent save"
                    if saved["result"] == "ok"
                    else b"independent original"
                )
                assert path.read_bytes() == expected
                results["conflicts"][mode + "_" + boundary] = {
                    "editor": saved["result"],
                    "restore_http": reply.status_code,
                    "task": status,
                    "expected_bytes": True,
                }
        private = ("sensitive-" + uuid4().hex).encode()
        path.write_bytes(private)
        idx = "/library/documents/index"
        search = "/library/documents/search"
        citation = "/library/documents/citation"

        async def hits(word):
            return (await c.post(search, json={"query": word})).json()

        async def reference(value):
            return (await c.get(citation, params={"reference": value})).status_code

        (await c.post(idx, json={"paths": [path.name]})).raise_for_status()
        first = (await hits(private.decode()))[0]["citation"]
        src = await protected(private)
        assert await reference(first) == 404
        (await c.post(idx, json={"paths": [path.name]})).raise_for_status()
        second = (await hits("bicycle"))[0]["citation"]
        (other.state.workspace / path.name).write_bytes(path.read_bytes())
        assert (await c2.post("/actions", json=body(src))).status_code == 409
        sibling = state.workspace / "sibling.md"
        sibling.write_bytes(path.read_bytes())
        assert (
            await c.post("/actions", json={**body(src), "target": sibling.name})
        ).status_code == 409
        assert (
            await c.post(
                "/actions", json={**body(src), "operation": "create", "content": "x"}
            )
        ).status_code == 422
        results["wrong_sibling"] = 409
        results["invalid_action_fields"] = 422
        key = {"Idempotency-Key": str(uuid4())}
        draft = (await c.post("/actions", json=body(src), headers=key)).json()
        assert (await c.post("/actions", json=body(src), headers=key)).json()[
            "approval"
        ] == draft["approval"]
        assert (
            await c.post(
                "/actions/" + draft["run"] + "/approve",
                json={"approval": src["approval"]},
            )
        ).status_code == 409
        for _ in range(2):
            assert (await c.get("/runs/" + draft["run"] + "/approval")).is_success
            assert path.read_bytes() == b"edited bicycle"
        ready, release = asyncio.Event(), asyncio.Event()

        async def late_preview():
            response = await c.get("/runs/" + draft["run"] + "/approval")
            ready.set()
            await release.wait()
            return response

        late = asyncio.create_task(late_preview())
        await asyncio.wait_for(ready.wait(), 2)
        (await confirm(c, draft)).raise_for_status()
        release.set()
        stale = (await late).json()
        assert (
            stale["run"] == draft["run"]
            and (await confirm(c, stale)).status_code == 409
        )
        results["late_preview_after_completion"] = {
            "stale_receipt": 409,
            "file_unchanged": path.read_bytes() == private,
        }
        assert path.read_bytes() == private and not state.undo.records
        assert (await confirm(c, draft)).status_code == 409
        assert (await c.post("/actions", json=body(src))).status_code == 409
        assert (await c.post("/actions", json=body(src), headers=key)).json() == {
            "run": draft["run"],
            "status": "completed",
        }
        feed = (await c.get("/health?workspace=true&notices_after=0")).json()[
            "notices"
        ]["items"]
        assert (
            sum(
                n["run"] == draft["run"] and n["kind"] == "operation_completed"
                for n in feed
            )
            == 1
        )
        assert await reference(second) == 404
        (await c.post(idx, json={"paths": [path.name]})).raise_for_status()
        assert (await hits(private.decode()))[0][
            "excerpt"
        ] == private.decode() and await reference(first) == 200
        results["restore_citations"] = {
            "old_stale_after_edit": 404,
            "edited_stale_after_restore": 404,
            "original_after_reindex": 200,
        }
        results["ownership_idempotency"] = {
            "cross_workspace": 409,
            "wrong_receipt": 409,
            "unchanged_preview_reads": 2,
            "terminal_replay": "completed",
            "duplicate_decision": 409,
            "consumed_source": 409,
            "terminal_notices": 1,
        }
        src = await protected(b"only-" + uuid4().hex.encode())
        secret = state.undo.records[src["run"]].original.decode()
        for url in (
            "/health?workspace=true&notices_after=0",
            "/permissions",
            "/audit",
            "/task-history",
            "/runs/" + src["run"] + "/events",
        ):
            r = await c.get(url)
            r.raise_for_status()
            assert secret not in r.text
        with state.history.tx() as db:
            assert secret not in "\n".join(db.iterdump())
        results["sensitivity"] = {"general_endpoints": 5, "absent_from_sql_dump": True}
        for title in ("first unrelated review", "second unrelated review"):
            cid = (
                await c.post("/library/conversations", json={"title": title})
            ).json()["id"]
            prefix = "/library/conversations/" + cid
            r = await c.post(prefix + "/turns", json={"prompt": "Reply briefly"})
            r.raise_for_status()
            for suffix in ("/memory", "/messages"):
                r = await c.get(prefix + suffix)
                r.raise_for_status()
                assert secret not in r.text
        assert len(calls) == 2 and all(secret not in wire for wire in calls)
        results["sensitivity"]["fixture_model_requests_without_original"] = len(calls)
        results["sensitivity"]["unrelated_conversations_checked"] = 2
        from nanobot.api import lifecycle

        deadline = state.undo.records[src["run"]].expiry
        with (
            patch.object(lifecycle, "EXPIRY_SWEEP_SECONDS", 0.002),
            patch("nanobot.api.reversible.monotonic", return_value=deadline + 1),
        ):
            task = asyncio.create_task(lifecycle.expire_authority(state))
            try:
                async with asyncio.timeout(2):
                    while state.undo.records:
                        await asyncio.sleep(0.004)
            finally:
                await lifecycle.stop_expiration(task)
        results["passive_expiry"] = True
        path.write_bytes(b"reject original")
        rejected = await proposal(
            c, operation="edit", target=path.name, protect=True, content="next"
        )
        (await confirm(c, rejected, "reject")).raise_for_status()
        assert (
            path.read_bytes() == b"reject original"
            and rejected["run"] not in state.undo.records
        )
        results["rejected_protected_edit_preserved"] = True
        for stage in ("reservation", "intent", "publish"):
            path.write_bytes(b"prepare")
            item = await proposal(
                c, operation="edit", target=path.name, protect=True, content="next"
            )
            if stage == "intent":
                with state.history.tx(True) as db:
                    db.execute(
                        "CREATE TRIGGER stop_intent BEFORE INSERT ON file_intent BEGIN SELECT RAISE(ABORT,'fixture'); END"
                    )
                try:
                    out = await confirm(c, item)
                finally:
                    with state.history.tx(True) as db:
                        db.execute("DROP TRIGGER stop_intent")
            else:
                obj, name = (
                    (state.undo, "prepare")
                    if stage == "reservation"
                    else (transaction, "transact")
                )
                with patch.object(obj, name, side_effect=OSError("fixture failure")):
                    out = await confirm(c, item)
            assert (
                out.is_error
                and path.read_bytes() == b"prepare"
                and item["run"] not in state.undo.records
            )
            results[stage + "_failure_http"] = out.status_code
        path.write_bytes(b"same")
        same = await proposal(
            c, operation="edit", target=path.name, content="same", protect=True
        )
        assert (
            await confirm(c, same)
        ).status_code == 409 and path.read_bytes() == b"same"
        results["noop_protected"] = 409
    return results


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="p903-review-") as tmp:
        isolate(Path(tmp) / "profile", True)
        result = asyncio.run(run())
    (HERE / "review.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
