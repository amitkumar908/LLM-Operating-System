"""Repeat every original eligible file on the final isolated candidate."""

import asyncio
import hashlib
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.with_name("phase-9.01"))]
from baseline import samples
from review import BACK, confirm, isolate, proposal


async def cases():
    from nanobot.api import transaction
    from nanobot.api.application import create_app
    from phase2_support import client_for

    assert Path(transaction.__file__).is_relative_to(BACK)
    result = {}
    app = create_app(rehearsal=True)
    async with client_for(app) as c:
        path = app.state.workspace / "check.md"
        for name, source in samples().items():
            before = source.encode()
            path.write_bytes(before)
            draft = await proposal(
                c,
                operation="edit",
                target=path.name,
                content="distinct edit",
                protect=True,
            )
            (await confirm(c, draft)).raise_for_status()
            assert path.read_bytes() == b"distinct edit"
            body = {
                "operation": "restore",
                "target": path.name,
                "undo_of": draft["run"],
            }
            item = await proposal(c, **body)
            assert (
                item["after"].encode() == before
                and item["original_run"] == draft["run"]
            )
            (await confirm(c, item)).raise_for_status()
            actual = path.read_bytes()
            assert actual == before and not app.state.undo.records
            assert (await c.get("/runs/" + item["run"])).json()["status"] == "completed"
            assert (await c.post("/actions", json=body)).status_code == 409
            result[name] = {
                "bytes": len(actual),
                "sha256": hashlib.sha256(actual).hexdigest(),
                "exact": True,
                "consumed": True,
            }
    return result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="p903-eligible-") as tmp:
        isolate(Path(tmp) / "profile", False)
        result = asyncio.run(cases())
    (HERE / "eligible.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
