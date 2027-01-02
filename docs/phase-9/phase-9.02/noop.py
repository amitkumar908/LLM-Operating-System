"""Check ambiguity when the source and proposed postcondition are byte-identical."""

import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from trial import TRIAL, confirm, proposal
from verify_phase3 import isolate


async def probe():
    from nanobot.api.application import create_app
    from phase2_support import client_for

    app = create_app(rehearsal=True)
    async with client_for(app) as c:
        p = app.state.workspace / "same.txt"
        p.write_bytes(b"same")
        item = await proposal(
            c, operation="edit", target=p.name, content="same", protect=True
        )
        outcome = await confirm(c, item)
        result = {
            "protected_edit_http": outcome.status_code,
            "available": item["run"] in app.state.undo.records,
        }
        if result["available"]:
            restore = await proposal(
                c, operation="restore", target=p.name, undo_of=item["run"]
            )
            status = await confirm(c, restore)
            result.update(
                restore_http=status.status_code,
                recorded=(await c.get("/runs/" + restore["run"])).json()["status"],
            )
        baseline = await proposal(c, operation="edit", target=p.name, content="same")
        result["ordinary_noop_approval_http"] = (await confirm(c, baseline)).status_code
        assert p.read_bytes() == b"same"
        return result


if __name__ == "__main__":
    arm = sys.argv[1]
    assert arm in ("before", "after")
    with tempfile.TemporaryDirectory(prefix="p9-noop-") as tmp:
        if arm == "before":
            prior = Path(tmp) / "prior"
            back = prior / "llm-os"
            shutil.copytree(
                TRIAL / "nanobot",
                back / "nanobot",
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            subprocess.run(
                [
                    "git",
                    "apply",
                    "--no-index",
                    "--reverse",
                    "--unidiff-zero",
                    str(HERE / "noop-fix.diff"),
                ],
                cwd=prior,
                check=True,
            )
            sys.path.insert(0, str(back))
        isolate(Path(tmp) / "profile", False)
        result = asyncio.run(probe())
        assert result["ordinary_noop_approval_http"] == 200
        if arm == "before":
            assert (
                result["available"]
                and result["recorded"] == "completed"
                and result["restore_http"] == 403
            )
        else:
            assert not result["available"] and result["protected_edit_http"] == 409
    (HERE / ("noop-" + arm + ".json")).write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
