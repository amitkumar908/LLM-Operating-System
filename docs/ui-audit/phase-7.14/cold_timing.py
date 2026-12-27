"""Collect same-origin Chrome navigation and render timings on fresh pairing pages."""

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-os"))
sys.path.insert(0, str(ROOT / "llm-os/tests/smoke"))
from verify_phase3 import isolate

with tempfile.TemporaryDirectory(prefix="p714-cold-") as directory:
    root = Path(directory)
    isolate(root, True)
    from phase2 import StaticFiles, local_browser, serve
    from phase705 import fixture
    from playwright.sync_api import sync_playwright

    _, app, _ = fixture(root)
    app.mount("/", StaticFiles(directory=ROOT / "os_frontend/dist", html=True))
    samples = []
    with serve(app) as origin, sync_playwright() as pw:
        for _ in range(5):
            with local_browser(pw) as browser:
                page = browser.new_page()
                page.goto(origin)
                page.get_by_label("Pairing code").wait_for()
                page.wait_for_function(
                    "performance.getEntriesByName('first-contentful-paint').length"
                )
                samples.append(
                    page.evaluate("""() => {
                    const n = performance.getEntriesByType('navigation')[0];
                    const times = {};
                    for (const k of ['responseStart','responseEnd','domInteractive','domContentLoadedEventEnd','loadEventEnd']) times[k] = n[k];
                    return {times, paint: performance.getEntriesByName('first-contentful-paint')[0].startTime,
                        resources: performance.getEntriesByType('resource').map(r => ({
                            path: new URL(r.name).pathname, end: r.responseEnd, bytes: r.transferSize
                        }))};
                }""")
                )
    (HERE / "cold-timing.json").write_text(json.dumps(samples, indent=2) + "\n", encoding="utf8")
