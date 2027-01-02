"""Separate visible palette timing from Playwright waits and record warm desktop workflows."""

import cProfile  # noqa: F401
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import ROOT, private, save

sys.path.insert(0, str(HERE.with_name("phase-8.03")))
from fastapi.responses import HTMLResponse
from phase2 import StaticFiles, local_browser, serve
from phase705 import fixture
from phase711 import launch
from phase712 import repair
from playwright.sync_api import sync_playwright
from startup_audit import MARKS, READ
from workflows import exercise, seed

HOOK = """() => {window.timings={}; const t=window.timings; const now=()=>performance.now();
document.addEventListener('click',e=>{if(e.target.closest('[aria-label="Command palette"],[title="Command palette"]'))t.openClick=now()},true);
document.addEventListener('keydown',e=>{if(e.key==='Enter')t.enter=now()},true);
const observer=new MutationObserver(()=>{
if(document.querySelector('dialog[open] input'))t.dialog??=now();
const w=document.querySelector('[role=region][aria-label=Files]');
if(w?.getClientRects().length)t.window??=now();
if(w?.querySelector('[title=n50]')?.getClientRects().length){t.row=now();observer.disconnect()}
});observer.observe(document.body,{subtree:true,attributes:true,childList:true});}"""


def review(root):
    docs, app, _ = fixture(root)
    for n in (50, 500, 1000):
        d = docs / f"n{n}"
        d.mkdir()
        for i in range(n):
            (d / f"{i:04}.txt").write_text("Survey fixture", encoding="utf8")
    (docs / "plan.md").write_text(
        "Site inspection\nThe Atlas audit deadline is Friday.", encoding="utf8"
    )

    @app.get("/assets/audit-control.html", response_class=HTMLResponse)
    def plain():
        return "<main>Local benchmark control</main>"

    app.mount("/", StaticFiles(directory=ROOT / "os_frontend/dist", html=True))
    rows = []
    with serve(app) as origin, sync_playwright() as pw:
        ids = seed(app.state.history)
        for i in range(10):
            for mode in ("plain", "application") if i % 2 else ("application", "plain"):
                start = time.perf_counter()
                with local_browser(pw) as browser:
                    launch_ms = 1000 * (time.perf_counter() - start)
                    p = browser.new_page()
                    p.add_init_script(MARKS)
                    p.goto(
                        origin
                        + ("/assets/audit-control.html" if mode == "plain" else "")
                    )
                    p.wait_for_function(
                        "performance.getEntriesByName('first-contentful-paint').length"
                    )
                    row = dict(
                        pair=i, mode=mode, launch_ms=launch_ms, **p.evaluate(READ)
                    )
                    if mode == "application":
                        at = time.perf_counter()
                        app.state.sessions.issue_code()
                        repair(p, app)
                        row["pair_to_connected_ms"] = 1000 * (time.perf_counter() - at)
                        p.evaluate(HOOK)
                        at = p.evaluate("performance.now()")
                        dialog, field = launch(p, "Files")
                        dialog.locator(".launcher-result").first.wait_for()
                        field.press("Enter")
                        p.get_by_role("region", name="Files", exact=True).get_by_title(
                            "n50", exact=True
                        ).wait_for()
                        row["palette"] = p.evaluate(
                            """at=>({marks:Object.fromEntries(Object.entries(timings).map(([k,v])=>[k,v-at])),
                        driverDone:performance.now()-at,resources:performance.getEntriesByType('resource').filter(r=>r.startTime>=at)
                          .map(r=>({kind:r.name.includes('/assets/')?'asset':new URL(r.name).pathname,begin:r.startTime-at,end:r.responseEnd-at}))})""",
                            at,
                        )
                    rows.append(row)
                    save(HERE / "interaction.json", rows)
        with local_browser(pw) as browser:
            p = browser.new_page(viewport={"width": 1366, "height": 850})
            p.goto(origin)
            app.state.sessions.issue_code()
            repair(p, app)
            save(HERE / "warm-workflows.json", exercise(p, app, ids, False))


if __name__ == "__main__":
    with private() as root:
        review(root)
