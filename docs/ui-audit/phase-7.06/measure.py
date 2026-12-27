"""Measure the production Files surface and authenticated loopback API on synthetic data."""

import json
import runpy
import statistics
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
BACK = HERE.parents[2] / "llm-os"


def measure(root):
    from phase2 import create_app, desktop
    from phase6 import working_set
    from playwright.sync_api import expect

    workspace = root / "workspace"
    workspace.mkdir()
    sizes = (10, 100, 500, 1000)
    for count in sizes:
        folder = workspace / f"group-{count}"
        folder.mkdir()
        for i in range(count):
            (folder / f"note-{i:04}.txt").write_text(
                f"Synthetic field record {i}.", encoding="utf8"
            )

    report = []
    app = create_app(workspace=workspace, history_directory=root / "history")
    with desktop(app) as page:
        origin = page.url.rstrip("/")
        headers = {
            "Authorization": "Bearer " + app.state.sessions.token,
            "Origin": origin,
        }
        page.get_by_role("button", name="Files", exact=True).click()
        view = page.get_by_role("main", name="Files")
        rows = view.locator(".explorer .dir-entry:visible")
        expect(rows).to_have_count(4)
        requests = []
        page.on(
            "request",
            lambda req: (
                requests.append(req.url)
                if urlsplit(req.url).path.startswith("/workspace/files")
                else None
            ),
        )
        cdp = page.context.new_cdp_session(page)

        def call(method, endpoint, **kwargs):
            start = time.perf_counter()
            response = page.request.fetch(
                origin + endpoint, method=method, headers=headers, **kwargs
            )
            assert response.ok, (endpoint, response.status)
            data = response.json()
            response.dispose()
            return data, 1000 * (time.perf_counter() - start)

        for count in sizes:
            folder = f"group-{count}"
            path = folder + "/note-0000.txt"
            term = f"sampleword{count}"
            index = "/library/documents/index"
            series = {}
            requests_per_open = []

            def sample(label, *args, series=series, **kwargs):
                value, elapsed = call(*args, **kwargs)
                series.setdefault(label, []).append(elapsed)
                return value

            for trial in range(3):
                result = sample(
                    "list",
                    "GET",
                    "/workspace/files",
                    params={"path": folder, "page_size": 50},
                )
                assert result["total"] == count and len(result["entries"]) == min(
                    count, 50
                )
                result = sample(
                    "filename",
                    "GET",
                    "/workspace/files",
                    params={"path": folder, "page_size": 50, "term": "0000"},
                )
                assert result["total"] == 1
                (workspace / path).write_text(
                    f"The {term} filing is revision {trial}.", encoding="utf8"
                )
                assert (
                    term
                    in sample(
                        "preview",
                        "GET",
                        "/workspace/files/read",
                        params={"path": path, "preview": "true"},
                    )["text"]
                )
                assert (
                    sample("changed_index", "POST", index, data={"paths": [path]})[
                        "changed"
                    ]
                    == 1
                )
                assert (
                    sample("unchanged_index", "POST", index, data={"paths": [path]})[
                        "changed"
                    ]
                    == 0
                )
                hits = sample(
                    "content",
                    "POST",
                    "/library/documents/search",
                    data={"query": term, "k": 10},
                )
                assert hits and all(hit["path"] == path for hit in hits)
                requests.clear()
                start = time.perf_counter()
                view.get_by_title(folder, exact=True).click()
                rows.first.wait_for()
                page.wait_for_function(
                    "n => document.querySelectorAll('.explorer .dir-entry').length === n",
                    arg=min(count, 50),
                )
                page.evaluate(
                    "new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
                )
                series.setdefault("open_and_paint", []).append(
                    1000 * (time.perf_counter() - start)
                )
                requests_per_open.append(len(requests))
                if count > 50 and trial == 0:
                    view.get_by_role("button", name="Next page").click()
                    expect(rows.first).to_have_attribute(
                        "title", folder + "/note-0050.txt"
                    )
                view.get_by_role("button", name="Parent").click()
                expect(rows).to_have_count(4)
            report.append(
                {
                    "files": count,
                    "rows": min(50, count),
                    "requests_per_open": requests_per_open,
                    "median_ms": {
                        k: round(statistics.median(v), 1) for k, v in series.items()
                    },
                    "renderer_js_heap_mib": round(
                        cdp.send("Runtime.getHeapUsage")["usedSize"] / 2**20, 1
                    ),
                    "python_process_working_set_mib": round(working_set() / 2**20, 1),
                }
            )
    return report


if __name__ == "__main__":
    sys.path[:0] = [
        str(BACK),
        str(BACK / "tests"),
        str(BACK / "tests/smoke"),
        str(BACK / "evals"),
    ]
    with tempfile.TemporaryDirectory(prefix="p706-measure-") as temp:
        root = Path(temp)
        runpy.run_path(str(BACK / "tests/smoke/verify_phase3.py"))["isolate"](
            root / "profile", True
        )
        result = measure(root)
    (HERE / "performance.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps(result))
