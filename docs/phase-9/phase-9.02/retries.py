"""Check acknowledgement loss, passive expiry and bounded disclosure through the real routes."""

import asyncio
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from trial import confirm, proposal
from verify_phase3 import isolate


async def test():
    from nanobot.api import lifecycle
    from nanobot.api.application import create_app
    from phase2_support import client_for

    app = create_app(rehearsal=True)
    async with client_for(app) as c:
        s = app.state
        path = s.workspace / "retry.md"
        private = "synthetic-" + uuid4().hex
        path.write_bytes(private.encode())
        edit = await proposal(
            c, operation="edit", target=path.name, content="edited", protect=True
        )
        (await confirm(c, edit)).raise_for_status()
        body = {"operation": "restore", "target": path.name, "undo_of": edit["run"]}
        headers = {"Idempotency-Key": str(uuid4())}
        # The server finished submission before the caller discarded its acknowledgement.
        first = await c.post("/actions", json=body, headers=headers)
        first.raise_for_status()
        replay = await c.post("/actions", json=body, headers=headers)
        item = replay.json()
        assert (
            item["run"] == first.json()["run"]
            and item["approval"] == first.json()["approval"]
        )
        assert (
            await c.post(
                "/actions/" + item["run"] + "/approve",
                json={"approval": edit["approval"]},
            )
        ).status_code == 409
        lost = await confirm(c, item)
        terminal = (await c.get("/runs/" + item["run"])).json()["status"]
        assert lost.status_code == 403 and terminal == "uncertain"
        duplicate = await confirm(c, item)
        terminal_replay = (await c.post("/actions", json=body, headers=headers)).json()
        assert (
            terminal_replay == {"run": item["run"], "status": "uncertain"}
            and duplicate.status_code == 409
        )
        urls = [
            "/health?workspace=true&notices_after=0",
            "/permissions",
            "/audit",
            "/task-history",
            "/runs/" + item["run"] + "/events",
        ]
        general = []
        for url in urls:
            response = await c.get(url)
            response.raise_for_status()
            assert private not in response.text
            general.append(response.json())
        terminal_notices = [
            row
            for row in general[0]["notices"]["items"]
            if row["run"] == item["run"] and row["kind"] == "uncertain"
        ]
        assert len(terminal_notices) == 1 and path.read_bytes() == b"edited"
        with s.history.tx() as db:
            assert private not in "\n".join(db.iterdump())
        deadline = s.undo.records[edit["run"]].expiry
        # Advance only the ephemeral snapshot clock. Use the production expiry loop.
        before = lifecycle.EXPIRY_SWEEP_SECONDS
        with (
            patch.object(lifecycle, "EXPIRY_SWEEP_SECONDS", 0.002),
            patch("nanobot.api.reversible.monotonic", return_value=deadline + 1),
        ):
            task = asyncio.create_task(lifecycle.expire_authority(s))
            try:
                async with asyncio.timeout(1):
                    while s.undo.records:
                        await asyncio.sleep(0.003)
            finally:
                await lifecycle.stop_expiration(task)
        assert lifecycle.EXPIRY_SWEEP_SECONDS == before
        return {
            "same_request_same_approval": True,
            "original_approval_refused": True,
            "recovered_terminal_without_reexecution": terminal,
            "duplicate_decision_http": duplicate.status_code,
            "terminal_notices": len(terminal_notices),
            "original_absent_from_sql_dump": True,
            "general_responses_without_original": len(urls),
            "passive_expiration": True,
        }


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="p9-retries-") as tmp:
        isolate(Path(tmp) / "profile", False)
        result = asyncio.run(test())
    (HERE / "retries.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
