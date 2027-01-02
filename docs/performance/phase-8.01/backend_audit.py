"""Measure isolated Python startup and instrument a synthetic request path."""

import asyncio
import json
import subprocess
import sys
import time
from uuid import uuid4

from bench import HERE, stats, timed


def children(root):
    samples = []
    for i in range(20):
        folder = root / f"child-{i}"
        folder.mkdir()
        start = time.perf_counter()
        with subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-X",
                "utf8",
                str(HERE / "backend_child.py"),
                str(folder),
            ],
            stdout=subprocess.PIPE,
            text=True,
        ) as proc:
            assert proc.stdout.readline().strip() == "started"
            mark = (time.perf_counter() - start) * 1000
            remaining, _ = proc.communicate(timeout=45)
            if proc.returncode:
                raise RuntimeError(f"Startup fixture failed: {proc.returncode}")
        row = json.loads(remaining.strip().splitlines()[-1])
        row["process_to_paired_health_ms"] = (row.pop("health_clock") - start) * 1000
        row["python_to_first_statement_ms"] = mark
        row["process_through_exit_ms"] = (time.perf_counter() - start) * 1000
        samples.append(row)
    return {key: stats([r[key] for r in samples]) for key in samples[0]}


async def loop_probe(root):
    from nanobot.api.application import create_app
    from nanobot.api.runs import Submit
    from phase2_support import client_for

    docs = root / "files"
    docs.mkdir()
    for i in range(32):
        (docs / f"survey{i}.md").write_text(
            "Field survey entry.\n" * 100, encoding="utf8"
        )
    app = create_app(workspace=docs, history_directory=root / "history")
    async with client_for(app) as client:
        payload = {"client_id": str(uuid4()), "prompt": "Synthetic survey"}
        checked = Submit.model_validate(payload)
        result = {
            key: stats([timed(fn)[0] for _ in range(100)])
            for key, fn in {
                "validate_submit_ms": lambda: Submit.model_validate(payload),
                "serialize_submit_ms": checked.model_dump_json,
                "bounded_file_read_ms": lambda: app.state.boundary.read(
                    "survey0.md", 65536
                ),
            }.items()
        }

        async def work():
            for _ in range(5):
                r = await client.post(
                    "/library/documents/index",
                    json={"paths": [p.name for p in docs.iterdir()], "rebuild": True},
                )
                r.raise_for_status()

        async def sample(task):
            delays = []
            while not task.done():
                start = time.perf_counter()
                await asyncio.sleep(0.005)
                delays.append(max(0, (time.perf_counter() - start) * 1000 - 5))
            await task
            return stats(delays)

        result["idle_5ms_lateness"] = await sample(
            asyncio.create_task(asyncio.sleep(0.5))
        )
        result["index_5ms_lateness"] = await sample(asyncio.create_task(work()))
    return result


def run(root):
    return {
        "fresh_process": children(root),
        "in_process": asyncio.run(loop_probe(root)),
        "conditions": "20 independent configured ASGI processes with synthetic config, empty SQLite and deterministic provider; OS cache uncontrolled. Process wall includes harness and shutdown, not just application startup.",
    }
