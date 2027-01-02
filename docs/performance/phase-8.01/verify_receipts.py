"""Verify that the saved benchmark receipts describe a complete, consistent offline run."""

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8-sig"))


def main():
    groups = (
        "startup",
        "backend",
        "imports",
        "transport",
        "pages",
        "storage",
        "ai",
        "execution",
        "capacity",
        "stability",
        "browser",
        "render",
    )
    reports = {group: load(group + ".json") for group in groups}
    bundle = load("bundle.json")
    revision = bundle["metadata"]["revision"]
    for group, report in reports.items():
        meta = report["metadata"]
        assert meta["group"] == group and meta["revision"] == revision, group
        assert meta["environment"]["usable_bytes"] > 0 and "working_tree" in meta, group

    startup = reports["startup"]["measurements"]["samples"]
    for mode in ("production", "development", "control"):
        for state in ("cold", "warm"):
            samples = startup[mode + "_" + state]
            assert len(samples) >= 20 and all(s["fcp_ms"] > 0 for s in samples)
        assert load("startup-trace.json")[mode]

    stability = reports["stability"]["measurements"]
    assert min(stability["window_cycles"], stability["navigation_cycles"]) >= 100
    assert stability["after_shutdown"] == {
        "history_lease": False,
        "pending": 0,
        "jobs": 0,
    }
    assert reports["execution"]["measurements"]["new_async_tasks_after_shutdown"] == 0
    assert reports["capacity"]["measurements"]["states"]["completed"] >= 100
    assert reports["transport"]["measurements"]["connections_after_shutdown"] == 0
    frozen = reports["ai"]["measurements"]["frozen"]["timed_outcome_counts"]
    assert frozen["expected"] == frozen["total"] == 120
    browser = reports["browser"]["measurements"]
    assert len(browser["workflow_ms"]) == 17 and browser["notification_ms"]["n"] == 6
    assert set(reports["storage"]["measurements"]["history"]) == {
        "100",
        "1000",
        "10000",
    }

    checklist = (HERE / "ACCEPTANCE.md").read_text(encoding="utf8")
    ids = [f"{i:02d}" for i in range(1, 41)]
    assert re.findall(r"^(\d\d)\. ", checklist, re.MULTILINE) == ids
    assert re.findall(r"^\| (\d\d) \| ", checklist, re.MULTILINE) == ids
    print(
        f"Verified {len(groups)} benchmark groups and 40 mapped requirements at {revision}."
    )


if __name__ == "__main__":
    main()
