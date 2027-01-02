"""Stop only our fixture child at real transaction boundaries; reopen the same synthetic rehearsal."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from review import confirm, proposal
from verify_phase3 import isolate


async def child(stage, identifier, output):
    from nanobot.api.application import create_app
    from phase2_support import client_for

    app = create_app(rehearsal=True, rehearsal_id=identifier)
    async with client_for(app) as client:
        path = app.state.workspace / "recovery.md"
        path.write_bytes(b"before")
        output.with_suffix(".path").write_text(str(path), encoding="utf8")
        src = await proposal(
            client, operation="edit", target=path.name, content="edited", protect=True
        )

        def stop():
            os._exit(73)

        if stage.startswith("edit_"):
            output.write_text(src["run"], encoding="ascii")
            if stage == "edit_before_reservation":
                app.state.undo.prepare = lambda *args: stop()
            else:
                install_cut(stage.removeprefix("edit_"), stop)
            await confirm(client, src)
        else:
            (await confirm(client, src)).raise_for_status()
            item = await proposal(
                client, operation="restore", target=path.name, undo_of=src["run"]
            )
            output.write_text(item["run"], encoding="ascii")
            if stage == "undo_pending":
                stop()
            if stage == "undo_terminal_db":
                from contextlib import contextmanager
                from unittest.mock import patch

                from nanobot.session import run_store

                move = run_store.move
                tx = app.state.history.tx

                def stop_terminal(history, rid, status, **kwargs):
                    if status != "completed":
                        return move(history, rid, status, **kwargs)

                    @contextmanager
                    def stop_before_sql_commit(*args, **kwargs):
                        with tx(*args, **kwargs) as db:
                            yield db
                            assert db.in_transaction
                            stop()

                    with patch.object(history, "tx", stop_before_sql_commit):
                        return move(history, rid, status, **kwargs)

                run_store.move = stop_terminal
            else:
                install_cut(stage.removeprefix("undo_"), stop)
            await confirm(client, item)


def install_cut(point, stop):
    from nanobot.api import transaction

    original = transaction.transact

    def interrupted(path, version, data, checkpoint, verify):
        if point == "after_intent":
            stop()

        def at(name):
            checkpoint(name)
            if name == point or (
                point == "external_original" and name == "before_commit"
            ):
                stop()

        return original(path, version, data, at, verify)

    transaction.transact = interrupted


async def verify(stage, identifier, rid, expected, content):
    from nanobot.api.application import create_app
    from phase2_support import client_for

    result = []
    for _ in range(2):
        app = create_app(rehearsal=True, rehearsal_id=identifier)
        async with client_for(app) as c:
            current = (await c.get("/runs/" + rid)).json()["status"]
            assert current == expected and not app.state.undo.records
            assert (app.state.workspace / "recovery.md").read_bytes() == content
            assert (await c.get("/runs/" + rid + "/approval")).status_code == 404
            assert (
                await c.post(
                    "/actions/" + rid + "/approve",
                    json={"approval": "consumed-fixture"},
                )
            ).status_code == 409
            with app.state.history.tx() as db:
                assert db.execute("pragma integrity_check").fetchone()[0] == "ok"
                assert not db.execute("pragma foreign_key_check").fetchall()
                count = db.execute(
                    "select count(*) from run_event where run=? and kind='intent_reconciled'",
                    (rid,),
                ).fetchone()[0]
            result.append(
                {
                    "status": current,
                    "original_edited_bytes": content == b"edited",
                    "expected_bytes_verified": True,
                    "snapshots": 0,
                    "integrity": "ok",
                    "reconciliations": count,
                }
            )
    return result


def main():
    initial = len(sys.argv) == 2 and sys.argv[1] == "initial"
    if len(sys.argv) > 1 and not initial:
        asyncio.run(child(sys.argv[1], sys.argv[2], Path(sys.argv[3])))
        raise AssertionError("Crash point was not reached")
    result = {}
    with tempfile.TemporaryDirectory(prefix="p9-crash-") as tmp:
        isolate(Path(tmp) / "profile", True)
        for stage, expected, content in [
            ("edit_before_reservation", "interrupted", b"before"),
            ("edit_after_intent", "uncertain", b"before"),
            ("edit_after_commit", "completed", b"edited"),
            ("undo_pending", "interrupted", b"edited"),
            ("undo_after_intent", "uncertain", b"edited"),
            ("undo_written", "uncertain", b"edited"),
            ("undo_before_commit", "uncertain", b"edited"),
            ("undo_after_commit", "completed" if initial else "uncertain", b"before"),
            *([] if initial else [("undo_terminal_db", "uncertain", b"before")]),
            (
                "undo_external_original",
                "completed" if initial else "uncertain",
                b"before",
            ),
        ]:
            identifier = str(uuid4())
            receipt = Path(tmp) / "run"
            p = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-X",
                    "utf8",
                    __file__,
                    stage,
                    identifier,
                    str(receipt),
                ],
                timeout=25,
                check=False,
            )
            assert p.returncode == 73
            if stage == "undo_external_original":
                only_fixture = Path(
                    receipt.with_suffix(".path").read_text(encoding="utf8")
                )
                assert (
                    only_fixture.is_relative_to(Path(tmp))
                    and only_fixture.read_bytes() == b"edited"
                )
                subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-c",
                        "from pathlib import Path;import sys;Path(sys.argv[1]).write_bytes(b'before')",
                        str(only_fixture),
                    ],
                    check=True,
                )
            # A process death before the intent leaves a pending run without authority.
            result[stage] = asyncio.run(
                verify(stage, identifier, receipt.read_text(), expected, content)
            )
    (HERE / ("recovery-initial.json" if initial else "recovery.json")).write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
