"""Build first, run two bounded independent offline test lanes, then verify shipping Files."""

import asyncio
import json
import runpy
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
previous = runpy.run_path(str(HERE.with_name("phase-8.02") / "regression.py"))
run, py = previous["run"], previous["PY"]
shared = str(HERE.with_name("phase-8.04") / "checks.py")


def lane(group, commands):
    records = {}
    for name, args, cwd in commands:
        run(name, args, cwd, records)
        (HERE / ("checks-" + group + ".json")).write_text(
            json.dumps(records, indent=2) + "\n", encoding="utf8"
        )
    return records


def smoke(names):
    return [
        (s, [*py, "llm-os/tests/smoke/verify_phase3.py", s], ROOT)
        for s in names.split()
    ]


def prior_work():
    sys.path.insert(0, str(HERE.with_name("phase-8.04")))
    from fixture import private, save, stats
    from phase2 import StaticFiles, serve
    from phase705 import fixture
    from playwright.sync_api import sync_playwright

    a = runpy.run_path(str(HERE.with_name("phase-8.04") / "equivalence.py"))["run"]
    b = runpy.run_path(str(HERE.with_name("phase-8.05") / "query_checks.py"))["run"]
    view = runpy.run_path(str(HERE.with_name("phase-8.03") / "files.py"))["run_page"]
    with private() as root, ExitStack() as stack:
        folders = [root / x for x in ("api", "db", "old", "final")]
        for folder in folders:
            folder.mkdir()
        records = {
            "directory": a(folders[0]),
            "memory": asyncio.run(b(folders[1]))["exact_ordered_pages"],
        }
        servers = {}
        for arm, folder, assets in (
            ("old", folders[2], ROOT / ".dist/phase-8.03/baseline"),
            ("final", folders[3], ROOT / "os_frontend/dist"),
        ):
            docs, app, _ = fixture(folder)
            for i in range(50):
                (docs / f"{i:04}.txt").write_text("Survey fixture", encoding="utf8")
            app.mount("/", StaticFiles(directory=assets, html=True))
            servers[arm] = (app, stack.enter_context(serve(app)))
        pw = stack.enter_context(sync_playwright())
        rows = {k: [] for k in servers}
        for i in range(8):
            for key in list(servers) if i % 2 else list(servers)[::-1]:
                data = view(pw, *servers[key])
                rows[key].append(data["first"]["row_ms"])
        records["shipping_files_ms"] = {
            k: {"raw": v, "summary": stats(v)} for k, v in rows.items()
        }
        assert stats(rows["final"])["median"] < stats(rows["old"])["median"]
        save(HERE / "prior-improvements.json", records)


def main():
    builds = [
        (folder + "_build", ["npm.cmd", "run", "build"], ROOT / folder)
        for folder in ("os_frontend", "llm-os/bridge")
    ]
    builds.extend(
        ("frontend_unit_" + s, ["npm.cmd", "run", "test:" + s], ROOT / "os_frontend")
        for s in ("commands", "windows")
    )
    build = lane("build", builds)
    if any(v["exit"] for v in build.values()):
        return 1
    one = smoke(
        "core permissions contracts reliability phase5 phase6 review6 grounding recovery"
    )
    one.extend(
        [
            ("wheel", [*py, "docs/performance/phase-8.02/wheel.py"], ROOT),
            ("mcp", [*py, "llm-os/tests/smoke/verify_phase4_install.py", "mcp"], ROOT),
        ]
    )
    one += smoke(
        "assistant files memory tasks task-checklist approvals settings palette"
    )
    two = smoke("onboarding browser accessibility")
    two.extend(
        (s, [*py, "docs/ui-audit/" + s + "/verify.py", "--workflows-only"], ROOT)
        for s in ("phase-7.03.1", "phase-7.04")
    )
    two.extend(
        (s, [*py, shared, "8.09", s], ROOT)
        for s in (
            "layout",
            "production",
            "development",
            "handover-production",
            "handover-development",
        )
    )
    with ThreadPoolExecutor(2) as pool:
        results = [
            pool.submit(lane, k, cmd) for k, cmd in (("backend", one), ("desktop", two))
        ]
        for job in results:
            build.update(job.result())
    build.update(
        lane("preserved", [("prior_improvements", [*py, __file__, "prior"], ROOT)])
    )
    (HERE / "checks-final.json").write_text(
        json.dumps(build, indent=2) + "\n", encoding="utf8"
    )
    return int(any(v["exit"] for v in build.values()))


if __name__ == "__main__":
    if sys.argv[1:] == ["prior"]:
        prior_work()
    else:
        raise SystemExit(main())
