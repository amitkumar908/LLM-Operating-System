"""Terminate only the fixture child after publication, then reopen the same synthetic sandbox."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

BACKEND = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(BACKEND), str(BACKEND / "tests")]


async def crash(identifier, key, receipt, stage):
    from phase2_support import client_for

    from nanobot.api import actions
    from nanobot.api.application import create_app

    app = create_app(rehearsal=True, rehearsal_id=identifier)
    async with client_for(app) as client:
        item = (
            await client.post("/actions", json=proposal(), headers={"Idempotency-Key": key})
        ).json()
        receipt.write_text(item["run"], encoding="ascii")
        publish = actions.apply_file

        def exit_after_publish(*args):
            if stage == "after_publish":
                publish(*args)
            os._exit(73)

        actions.apply_file = exit_after_publish
        await client.post(
            "/actions/" + item["run"] + "/approve", json={"approval": item["approval"]}
        )


def proposal():
    return {"operation": "create", "target": "proof.txt", "content": "Published once"}


@pytest.mark.parametrize("stage", ["before_publish", "after_publish"])
async def test_crash_at_real_file_publication(tmp_path, stage):
    from phase2_support import client_for

    from nanobot.api.application import create_app

    identifier, key = str(uuid4()), str(uuid4())
    receipt = tmp_path / "run-id"
    child = await asyncio.to_thread(
        subprocess.run,
        [sys.executable, "-I", __file__, identifier, key, str(receipt), stage],
        timeout=15,
    )
    assert child.returncode == 73
    rid = receipt.read_text(encoding="ascii")
    expected = "completed" if stage == "after_publish" else "uncertain"
    for _ in range(2):
        app = create_app(rehearsal=True, rehearsal_id=identifier)
        async with client_for(app) as client:
            assert (await client.get("/runs/" + rid)).json()["status"] == expected
            assert (
                await client.post("/actions", json=proposal(), headers={"Idempotency-Key": key})
            ).json() == {"run": rid, "status": expected}
            files = list(app.state.workspace.iterdir())
            if stage == "after_publish":
                assert len(files) == 1 and files[0].read_bytes() == b"Published once"
            else:
                assert files == []
            events = (await client.get("/runs/" + rid + "/events")).json()
            assert sum(e["kind"] == "intent_reconciled" for e in events) == 1


if __name__ == "__main__":
    asyncio.run(crash(sys.argv[1], sys.argv[2], Path(sys.argv[3]), sys.argv[4]))
