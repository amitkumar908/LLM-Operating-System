"""Paired, production Files click-to-result measurements, with per-navigation browser clocks."""

import argparse
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.with_name("phase-8.01"))]
from bench import isolate, stats
from phase2 import StaticFiles, local_browser, serve
from phase705 import button, fixture
from phase712 import repair
from playwright.sync_api import sync_playwright
from replay import ROOT, save

OBSERVER = """() => {
  const marks = {};
  const now = () => performance.now();
  const visible = el => el && !el.disabled && el.checkVisibility() && el.getClientRects().length;
  let finish;
  window.filesDone = new Promise(resolve => {finish=resolve});
  const selector = 'nav[aria-label="Applications"] button[aria-label="Files"]';
  const sample = () => {
    if (!marks.click) return;
    const main = document.querySelector('main[aria-label="Files"]');
    if (main) marks.navigation ??= now();
    if (main?.textContent.includes('Opening application…')) marks.fallback ??= now();
    if (visible(main?.querySelector('.explorer select'))) marks.controls ??= now();
    const row = main?.querySelector('button[title="0000.txt"]');
    if (visible(row)) marks.row ??= now();
  };
  const observer = new MutationObserver(sample);
  observer.observe(document.body,{childList:true, subtree:true, attributes:true});
  const tick = () => {
    sample();
    if (marks.row && marks.controls) {
      requestAnimationFrame(() => {marks.frame=now();observer.disconnect();finish(marks)});
    } else requestAnimationFrame(tick);
  };
  const capture = event => {
    if (!event.target.closest(selector)) return;
    document.removeEventListener('click',capture,true);
    marks.click=now();requestAnimationFrame(tick);
  };
  document.addEventListener('click',capture,true);
}"""

RESOURCES = """() => performance.getEntriesByType('resource').map(r=>({
  path:new URL(r.name).pathname, start:r.startTime, end:r.responseEnd,
  request:r.requestStart, headers:r.responseStart, bytes:r.transferSize
}))"""


def metrics(cdp):
    return {
        r["name"]: r["value"] for r in cdp.send("Performance.getMetrics")["metrics"]
    }


def run_page(pw, app, origin):
    with (
        local_browser(pw) as browser,
        browser.new_context(service_workers="block") as ctx,
    ):
        page = ctx.new_page()
        faults = []
        page.on("pageerror", lambda _: faults.append("pageerror"))
        page.set_default_timeout(8000)
        cdp = ctx.new_cdp_session(page)
        cdp.send("Performance.enable")
        page.goto(origin)
        page.bring_to_front()
        repair(page, app)
        page.wait_for_function(
            "performance.getEntriesByName('first-contentful-paint').length"
        )
        fcp = page.evaluate(
            "performance.getEntriesByName('first-contentful-paint')[0].startTime"
        )
        initial = page.evaluate(RESOURCES)
        result = {
            "fcp_ms": fcp,
            "requests_before_files": len(initial),
            "assets_before_files": sum(
                r["path"].startswith("/assets/") for r in initial
            ),
            "files_api_before_open": sum(
                r["path"] == "/workspace/files" for r in initial
            ),
        }
        for state in ("first", "second", "repeat"):
            if state != "first":
                button(page, "Assistant").click()
                page.get_by_role("main", name="Assistant", exact=True).wait_for()
            page.evaluate(OBSERVER)
            before = metrics(cdp)
            start = time.perf_counter()
            button(page, "Files").click()
            page.get_by_label("Search scope").wait_for()
            controls_wall = (time.perf_counter() - start) * 1000
            marks = page.evaluate(
                "() => Promise.race([window.filesDone,new Promise((_,r)=>setTimeout(()=>r(Error('No usable Files row')),8000))])"
            )
            wall = (time.perf_counter() - start) * 1000
            after = metrics(cdp)
            at = marks.pop("click")
            resources = [r for r in page.evaluate(RESOURCES) if r["start"] >= at]
            listings = [r for r in resources if r["path"] == "/workspace/files"]
            chunks = [
                r
                for r in resources
                if r["path"].startswith("/assets/") and r["path"].endswith(".js")
            ]
            result[state] = {
                **{key + "_ms": round(v - at, 3) for key, v in marks.items()},
                "driver_controls_ms": controls_wall,
                "driver_frame_ms": wall,
                "list_requests": len(listings),
                "chunk_requests": len(chunks),
                "chunk_last_end_ms": max((r["end"] - at for r in chunks), default=None),
                "list_start_ms": listings[0]["start"] - at if listings else None,
                "list_ttfb_ms": listings[0]["headers"] - listings[0]["request"]
                if listings
                else None,
                "list_end_ms": listings[0]["end"] - at if listings else None,
                **{
                    k + "_ms": (after[k] - before[k]) * 1000
                    for k in (
                        "TaskDuration",
                        "ScriptDuration",
                        "LayoutDuration",
                        "RecalcStyleDuration",
                    )
                },
            }
        urls = page.evaluate("performance.getEntriesByType('resource').map(r=>r.name)")
        assert not faults and all(
            urlsplit(url).netloc == urlsplit(origin).netloc for url in urls
        )
        assert result["files_api_before_open"] == 0
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("diagnose", "compare"))
    args = parser.parse_args()
    arms = ("baseline",) if args.mode == "diagnose" else ("baseline", "candidate")
    with tempfile.TemporaryDirectory(prefix="p803-files-") as tmp, ExitStack() as stack:
        root = Path(tmp)
        isolate(root / "profile", True)
        servers = {}
        for arm in arms:
            folder = root / arm
            folder.mkdir()
            docs, app, _ = fixture(folder)
            for i in range(50):
                (docs / f"{i:04}.txt").write_text("Survey fixture", encoding="utf8")
            app.mount(
                "/", StaticFiles(directory=ROOT / ".dist/phase-8.03" / arm, html=True)
            )
            servers[arm] = (app, stack.enter_context(serve(app)))
        pw = stack.enter_context(sync_playwright())
        for series in range(1 if args.mode == "diagnose" else 2):
            rows = []
            for i in range(8 if args.mode == "diagnose" else 20):
                for arm in arms if (i + series) % 2 == 0 else arms[::-1]:
                    rows.append(dict(arm=arm, pair=i, **run_page(pw, *servers[arm])))
            summary = {}
            for arm in arms:
                samples = [r for r in rows if r["arm"] == arm]
                summary[arm] = {
                    state: {
                        key: stats(vals)
                        for key in samples[0][state]
                        if (
                            vals := [
                                r[state][key]
                                for r in samples
                                if r[state].get(key) is not None
                            ]
                        )
                    }
                    for state in ("first", "second", "repeat")
                }
            save(
                f"files-{args.mode}-{series + 1}.json",
                {"rows": rows, "summary": summary},
            )
            print("Saved", args.mode, series + 1, flush=True)


if __name__ == "__main__":
    main()
