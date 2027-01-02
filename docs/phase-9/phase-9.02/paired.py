"""Alternate original and protected application requests in distinct offline Python processes."""

import asyncio
import json
import statistics
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.with_name("phase-9.01")))
from baseline import confirm, distribution, measured, proposal, samples


async def worker(arm):
    repo = ROOT if arm == "phase8" else ROOT / ".dist/phase-9-trial"
    back = repo / "llm-os"
    sys.path[:0] = [str(back), str(back / "tests"), str(back / "tests/smoke")]
    from verify_phase3 import isolate

    with tempfile.TemporaryDirectory(prefix="p9-pair-") as tmp:
        isolate(Path(tmp) / "profile", False)
        from nanobot.api import actions
        from nanobot.api.application import create_app
        from phase2_support import client_for

        assert Path(actions.__file__).is_relative_to(back)
        app = create_app(rehearsal=True)
        async with client_for(app) as client:
            path = app.state.workspace / "paired.md"
            for line in sys.stdin:
                label = line.strip()
                before = samples()[label]
                path.write_bytes(before.encode())
                opts = {"protect": True} if arm == "candidate" else {}
                edit, open_ms = await measured(
                    proposal(
                        client,
                        operation="edit",
                        target=path.name,
                        content="edited",
                        **opts,
                    )
                )
                res, edit_ms = await measured(confirm(client, edit))
                res.raise_for_status()
                if arm == "phase8":
                    fields = {
                        "operation": "edit",
                        "target": path.name,
                        "content": before,
                    }
                else:
                    fields = {
                        "operation": "restore",
                        "target": path.name,
                        "undo_of": edit["run"],
                    }
                next_item, preview_ms = await measured(proposal(client, **fields))
                res, apply_ms = await measured(confirm(client, next_item))
                exact = path.read_bytes() == before.encode()
                assert (
                    (res.is_success and exact)
                    if arm == "phase8"
                    else (res.status_code == 403 and not exact)
                )
                print(
                    json.dumps(
                        {
                            "edit_preview": open_ms,
                            "edit_approval": edit_ms,
                            "recovery_preview": preview_ms,
                            "recovery_approval": apply_ms,
                            "recovery_total": preview_ms + apply_ms,
                            "exact": exact,
                        }
                    ),
                    flush=True,
                )


def compare():
    assert (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        == "58e170df75b9c87d566abb72ff125f028fbf6b52"
    )
    result = {}
    with ExitStack() as stack:
        workers = {
            k: stack.enter_context(
                subprocess.Popen(
                    [sys.executable, "-I", "-X", "utf8", __file__, k],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    text=True,
                )
            )
            for k in ("phase8", "candidate")
        }
        try:
            for label in ("short_english", "long", "near_limit"):
                rows = {k: [] for k in workers}
                for i in range(21):
                    for k in (
                        ("phase8", "candidate")
                        if i % 2 == 0
                        else ("candidate", "phase8")
                    ):
                        p = workers[k]
                        p.stdin.write(label + "\n")
                        p.stdin.flush()
                        v = json.loads(p.stdout.readline())
                        if i:
                            rows[k].append(v)
                reports = {
                    k: {
                        field: distribution([r[field] for r in rr])
                        for field in rr[0]
                        if field != "exact"
                    }
                    for k, rr in rows.items()
                }
                overhead = [
                    b["edit_approval"] - a["edit_approval"]
                    for a, b in zip(rows["phase8"], rows["candidate"], strict=True)
                ]
                result[label] = {
                    "arms": reports,
                    "median_paired_edit_delta_ms": statistics.median(overhead),
                    "raw_pairs_ms": rows,
                }
        finally:
            for p in workers.values():
                p.stdin.close()
        assert all(p.wait(timeout=30) == 0 for p in workers.values())
    (HERE / "paired.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        asyncio.run(worker(sys.argv[1]))
    else:
        compare()
