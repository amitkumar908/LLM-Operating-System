"""Profile synthetic authenticated API pages and two cold render paths on loopback."""

import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [
    str(ROOT / "llm-os"),
    str(ROOT / "llm-os/tests/smoke"),
    str(HERE.parent / "phase-7.14"),
]
from verify_phase3 import isolate


def pages(root):
    from phase2 import desktop
    from phase705 import fixture
    from session_handover import client
    from stability import distribution

    docs, app, _ = fixture(root)
    for i in range(80):
        (docs / f"Survey-{i}.md").write_text("Field report", encoding="utf8")
    with desktop(app) as page, client(page, app) as owner:
        store = app.state.history
        cid = store.create("Field archive")
        for i in range(80):
            run = store.begin(cid, f"Section {i}")
            store.finish(
                run, "completed", [{"role": "assistant", "content": "Recorded"}]
            )
            store.remember(cid, f"Survey priority {i}", "project")
        base = "/library/conversations/" + cid
        routes = {
            "messages": base + "/messages?limit=20",
            "files": "/workspace/files?page_size=20",
            "memory": base + "/memory-page?term=priority&limit=20",
            "tasks": "/task-history?limit=20",
        }
        samples = {k: [] for k in routes}
        for _ in range(20):
            for key, url in routes.items():
                start = time.perf_counter()
                response = owner.get(url)
                response.raise_for_status()
                payload = response.json()
                assert payload
                samples[key].append(1000 * (time.perf_counter() - start))
        return {k: distribution(v) for k, v in samples.items()}


def paint(root):
    from fastapi.responses import HTMLResponse
    from phase2 import StaticFiles, local_browser, serve
    from phase705 import fixture
    from playwright.sync_api import sync_playwright

    _, app, _ = fixture(root)

    @app.get("/assets/control.html", response_class=HTMLResponse)
    def control():
        return "<main>Pairing fixture</main>"

    app.mount("/", StaticFiles(directory=ROOT / "os_frontend/dist", html=True))
    samples = {"app": [], "control": []}
    with serve(app) as origin, sync_playwright() as pw:
        for i in range(6):
            for key in ("app", "control") if i % 2 == 0 else ("control", "app"):
                with local_browser(pw) as browser:
                    page = browser.new_page()
                    page.add_init_script("""new MutationObserver((_,observer)=>{
                      if (document.querySelector('main,form')) {
                        performance.mark('content-attached'); observer.disconnect();
                      }
                    }).observe(document,{subtree:true,childList:true});""")
                    page.goto(
                        origin + ("/" if key == "app" else "/assets/control.html")
                    )
                    page.wait_for_function(
                        "performance.getEntriesByName('first-contentful-paint').length"
                    )
                    samples[key].append(
                        page.evaluate("""() => ({
                       attached:performance.getEntriesByName('content-attached')[0]?.startTime,
                       load:performance.getEntriesByType('navigation')[0].loadEventEnd,
                       fcp:performance.getEntriesByName('first-contentful-paint')[0].startTime
                    })""")
                    )
    return {
        k: {
            "samples_ms": v,
            "median_ms": {
                metric: statistics.median(row[metric] for row in v) for metric in v[0]
            },
        }
        for k, v in samples.items()
    }


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="p7-prof-") as temp:
        root = Path(temp)
        isolate(root / "profile", True)
        for name, fn in [("pages", pages), ("paint", paint)]:
            folder = root / name
            folder.mkdir()
            print(name, json.dumps(fn(folder)), flush=True)
