"""Exercise the isolated candidate through authenticated API requests; save counts and timings."""

import asyncio
import ctypes
import json
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.with_name("phase-9.01")))
from baseline import confirm, distribution, measured, proposal, samples

TRIAL = ROOT / ".dist/phase-9-trial/llm-os"
sys.path[:0] = [str(TRIAL), str(TRIAL / "tests"), str(TRIAL / "tests/smoke")]


def size_db(state):
    return sum(
        p.stat().st_size
        for p in state.history.directory.rglob("*")
        if p.is_file() and p.suffix in (".sqlite3", ".db")
    )


def rss():
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (k, ctypes.c_size_t)
            for k in ("peak", "current", "p1", "p2", "p3", "p4", "p5", "p6")
        ]

    info = Counters()
    info.cb = ctypes.sizeof(info)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(
        wintypes.HANDLE(-1), ctypes.byref(info), info.cb
    )
    return info.current


async def candidate():
    from nanobot.api import actions
    from nanobot.api.application import create_app
    from nanobot.permissions.workspace import open_for_observation
    from phase2_support import client_for, paired_client

    assert Path(actions.__file__).is_relative_to(TRIAL)
    app = create_app(rehearsal=True)
    result = {"cases": {}, "checks": {}, "sizes": {}}
    gates = result["checks"]
    async with client_for(app) as client:
        state = app.state
        path = state.workspace / "trial.md"

        async def edit(text, after="revised", protect=True):
            path.write_bytes(text.encode())
            item = await proposal(
                client,
                operation="edit",
                target=path.name,
                content=after,
                protect=protect,
            )
            response = await confirm(client, item)
            response.raise_for_status()
            assert path.read_bytes() == after.encode()
            return item

        def restore_body(src):
            return {"operation": "restore", "target": path.name, "undo_of": src["run"]}

        async def undo(src):
            return await proposal(client, **restore_body(src))

        def held():
            return sum(len(r.original) for r in state.undo.records.values())

        for name, text in samples().items():
            src = await edit(text)
            item = await undo(src)
            assert (
                item["before"] == "revised"
                and item["after"].encode() == text.encode()
                and item["original_run"] == src["run"]
            )
            assert path.read_bytes() == b"revised"
            res = await confirm(client, item)
            terminal = (await client.get("/runs/" + item["run"])).json()["status"]
            result["cases"][name] = {
                "bytes": len(text.encode()),
                "exact_preview": True,
                "approval_http": res.status_code,
                "exact_restored": path.read_bytes() == text.encode(),
                "edited_preserved": path.read_bytes() == b"revised",
                "run_status": terminal,
                "snapshot_remains": src["run"] in state.undo.records,
            }
        src = await edit("before")
        item = await undo(src)
        assert (
            await confirm(client, item, "reject")
        ).is_success and path.read_bytes() == b"revised"
        gates["reject_keeps_snapshot"] = src["run"] in state.undo.records
        item = await undo(src)
        state.approvals[item["run"]] = actions.replace(
            state.approvals[item["run"]], expires=0
        )
        gates["expired_approval"] = (await confirm(client, item)).status_code
        item = await undo(src)
        path.write_bytes(b"newer saved version")
        gates["intervening_save"] = (await confirm(client, item)).status_code
        assert path.read_bytes() == b"newer saved version"
        for operation in ("rename", "replace_equal_bytes", "delete"):
            src = await edit("original")
            item = await undo(src)
            if operation == "rename":
                path.rename(path.with_suffix(".away"))
            elif operation == "replace_equal_bytes":
                tmp = path.with_suffix(".replacement")
                tmp.write_bytes(path.read_bytes())
                tmp.replace(path)
            else:
                path.unlink()
            gates[operation] = (await confirm(client, item)).status_code
            assert gates[operation] >= 400
        src = await edit("older")
        newer = await edit("newer")
        assert src["run"] not in state.undo.records
        gates["superseded"] = (
            await client.post("/actions", json=restore_body(src))
        ).status_code
        key = {"Idempotency-Key": str(uuid4())}
        a, b = await asyncio.gather(
            *(
                client.post("/actions", json=restore_body(newer), headers=key)
                for _ in range(2)
            )
        )
        assert a.is_success and b.is_success and a.json()["run"] == b.json()["run"]
        item = a.json()
        double = await asyncio.gather(confirm(client, item), confirm(client, item))
        gates["same_request_same_run"] = True
        gates["double_confirmation_statuses"] = [r.status_code for r in double]
        gates["double_confirmation_effects"] = int(path.read_bytes() != b"revised")
        src = await edit("expiry")
        item = await undo(src)
        state.undo.records[src["run"]] = actions.replace(
            state.undo.records[src["run"]], expiry=0
        )
        gates["expired_snapshot"] = (await confirm(client, item)).status_code
        gates["expired_cleaned"] = not state.undo.records
        src = await edit("enforce ownership")
        item = await undo(src)
        async with paired_client(app) as replacement:
            gates["revoked_owner"] = (await confirm(client, item)).status_code
            gates["new_owner_old_approval"] = (
                await confirm(replacement, item)
            ).status_code
            assert not state.undo.records and path.read_bytes() == b"revised"
            client.headers.update(replacement.headers)
        for i in range(8):
            f = state.workspace / f"cap-{i}.txt"
            f.write_bytes(b"a" * 32768)
            x = await proposal(
                client, operation="edit", target=f.name, content="b", protect=True
            )
            (await confirm(client, x)).raise_for_status()
        assert held() == 262144
        gates["full_bytes"] = held()
        p = state.workspace / "over.txt"
        p.write_bytes(b"one")
        x = await proposal(
            client, operation="edit", target=p.name, content="b", protect=True
        )
        gates["capacity_refusal"] = (await confirm(client, x)).status_code
        assert p.read_bytes() == b"one"
        start = time.perf_counter_ns()
        state.undo.records.clear()
        result["clear_full_store_ms"] = (time.perf_counter_ns() - start) / 1e6
        path.write_bytes(b"x" * 32769)
        gates["over_limit"] = (
            await client.post(
                "/actions",
                json={
                    "operation": "edit",
                    "target": path.name,
                    "content": "r",
                    "protect": True,
                },
            )
        ).status_code
        # Bound empty snapshots separately from payload bytes.
        for i in range(32):
            f = state.workspace / f"zero-{i}.txt"
            f.write_bytes(b"")
            x = await proposal(
                client, operation="edit", target=f.name, content="b", protect=True
            )
            (await confirm(client, x)).raise_for_status()
        assert len(state.undo.records) == 32 and held() == 0
        x = await proposal(
            client, operation="edit", target=p.name, content="b", protect=True
        )
        gates["metadata_capacity_refusal"] = (await confirm(client, x)).status_code
        state.undo.records.clear()
        for label in ("short_english", "long", "near_limit"):
            text = samples()[label]
            arm = {
                k: []
                for k in (
                    "ordinary_edit",
                    "protected_edit",
                    "undo_request_with_preview",
                    "reread_preview",
                    "guarded_approval_attempt",
                    "recovery_attempt",
                    "ordinary_cpu",
                    "protected_cpu",
                    "undo_cpu",
                    "reserve",
                )
            }
            db = []
            events = []
            mem = []
            reserve = state.undo.prepare
            durations = []

            def instrument(*args, reserve=reserve, durations=durations):
                start = time.perf_counter_ns()
                out = reserve(*args)
                durations.append((time.perf_counter_ns() - start) / 1e6)
                return out

            with patch.object(state.undo, "prepare", instrument):
                for i in range(21):
                    for protected in (False, True) if i % 2 == 0 else (True, False):
                        path.write_bytes(text.encode())
                        x = await proposal(
                            client,
                            operation="edit",
                            target=path.name,
                            content="revised",
                            protect=protected,
                        )
                        cpu = time.process_time_ns()
                        before_rss = rss()
                        r, t = await measured(confirm(client, x))
                        r.raise_for_status()
                        spent = (time.process_time_ns() - cpu) / 1e6
                        if i:
                            k = "protected" if protected else "ordinary"
                            arm[k + "_edit"].append(t)
                            arm[k + "_cpu"].append(spent)
                        if protected:
                            before = size_db(state)
                            with state.history.tx() as conn:
                                seq = conn.execute(
                                    "select count(*) from run_event"
                                ).fetchone()[0]
                            cpu = time.process_time_ns()
                            u, req = await measured(undo(x))
                            look, review = await measured(
                                client.get("/runs/" + u["run"] + "/approval")
                            )
                            look.raise_for_status()
                            r, t = await measured(confirm(client, u))
                            if i:
                                arm["undo_cpu"].append(
                                    (time.process_time_ns() - cpu) / 1e6
                                )
                                arm["undo_request_with_preview"].append(req)
                                arm["reread_preview"].append(review)
                                arm["guarded_approval_attempt"].append(t)
                                arm["recovery_attempt"].append(req + t)
                                arm["reserve"].append(durations[-1])
                                mem.append(rss() - before_rss)
                                db.append(size_db(state) - before)
                                with state.history.tx() as conn:
                                    events.append(
                                        conn.execute(
                                            "select count(*) from run_event"
                                        ).fetchone()[0]
                                        - seq
                                    )
                        state.undo.records.clear()
            result["sizes"][label] = {
                "timings": {k: distribution(v) for k, v in arm.items()},
                "db_growth_per_attempt_bytes": db,
                "new_run_events": events,
                "rss_change_bytes_samples": mem,
            }
        src = await edit("a" * 32768)
        tracemalloc.start()
        before = tracemalloc.get_traced_memory()[0]
        for i in range(6):
            f = state.workspace / f"ram-{i}.txt"
            f.write_bytes(b"x" * 32768)
            x = await proposal(
                client, operation="edit", target=f.name, content="b", protect=True
            )
            (await confirm(client, x)).raise_for_status()
        after, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        result["instrumented_memory"] = {
            "additional_original_bytes": 6 * 32768,
            "python_live_delta": after - before,
            "peak_over_start": peak - before,
        }
        # Independent compatibility check on disposable siblings, outside application data.
        replacement = path.with_suffix(".stage")
        replacement.write_bytes(b"restored")
        stream, strong = open_for_observation(path, True)
        with stream:
            assert strong
            try:
                replacement.replace(path)
                outcome = "published"
            except OSError as exc:
                outcome = exc.winerror
        result["native_locked_replace"] = outcome
        replacement.unlink(missing_ok=True)
    gates["shutdown_empty"] = not app.state.undo.records
    regular = create_app()
    async with client_for(regular) as client:
        gates["read_only_workspace"] = (
            await client.post(
                "/actions",
                json={
                    "operation": "restore",
                    "target": "trial.md",
                    "undo_of": src["run"],
                },
            )
        ).status_code
    return result


if __name__ == "__main__":
    from verify_phase3 import isolate

    with tempfile.TemporaryDirectory(prefix="p9-candidate-") as tmp:
        isolate(Path(tmp) / "profile", False)
        result = asyncio.run(candidate())
    (HERE / "trial.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
