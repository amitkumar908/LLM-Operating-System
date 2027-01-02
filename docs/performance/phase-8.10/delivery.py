"""Measure committed terminal events against badge changes in five heartbeat blocks."""

import sys
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import ROOT, private, save
from phase2 import StaticFiles, local_browser, new_chat, serve
from phase705 import fixture
from phase712 import repair
from playwright.sync_api import expect, sync_playwright


def measure(folder, arm, output):
    _, app, _ = fixture(folder)
    build = ROOT / (
        ".dist/phase-8.03/candidate" if arm == "original" else "os_frontend/dist"
    )
    app.mount("/", StaticFiles(directory=build, html=True))
    rows = []
    with serve(app) as origin, sync_playwright() as pw, local_browser(pw) as browser:
        p = browser.new_page()
        p.goto(origin)
        repair(p, app)
        new_chat(p, "Observed")
        field = p.get_by_label("Message", exact=True)
        store = app.state.history
        with store.tx() as db:
            cid = db.execute(
                "select id from conversation where title='Observed'"
            ).fetchone()[0]
        p.evaluate(r"""() => {window.badges=[];const el=document.querySelector('[title="Notification Center"]');
            new MutationObserver(()=>{const n=Number(el.getAttribute('aria-label').match(/(\d+) unread/)?.[1]);
              window.badges.push([n,Date.now()])}).observe(el,{attributes:true,attributeFilter:['aria-label']})}""")
        for block in range(6):
            watched = block < 5
            with p.expect_response(
                lambda r: urlsplit(r.url).path == "/health", timeout=21000
            ):
                pass
            base = p.evaluate("performance.now()")
            commits = []
            for j in range(4):
                offset = 0.15 + (j * 3) + (block % 3) * 0.65
                p.wait_for_timeout(
                    max(1, base + offset * 1000 - p.evaluate("performance.now()"))
                )
                if watched:
                    field.fill(f"Offline observation {block}-{j}")
                    field.press("Enter")
                    expect(
                        p.get_by_text("Notebook response.", exact=True)
                    ).to_have_count(len(rows) + j + 1)
                else:
                    rid = store.begin(cid, "Background observation")
                    store.finish(rid, "completed")
                with store.tx() as db:
                    seq, stamp = db.execute(
                        "select e.seq,e.at from run_event e join run r on r.id=e.run where r.conversation=? and e.kind='completed' order by e.seq desc limit 1",
                        (cid,),
                    ).fetchone()
                assert seq not in [c[0] for c in commits]
                commits.append((seq, stamp, offset))
            count = len(rows) + 4
            p.wait_for_function(
                "n=>window.badges.some(([v])=>v===n)", arg=count, timeout=21000
            )
            badges = p.evaluate("window.badges")
            for _, stamp, offset in commits:
                delivered = next(t for v, t in badges if v >= len(rows) + 1)
                latency = round(delivered - stamp * 1000, 2)
                assert 0 <= latency < 21000
                rows.append(
                    {
                        "watched": watched,
                        "block": block,
                        "offset_s": offset,
                        "latency_ms": latency,
                    }
                )
            save(output / ("delivery-" + arm + ".json"), rows)


if __name__ == "__main__":
    with private() as root:
        output = HERE / "final" if sys.argv[2:] == ["final"] else HERE
        output.mkdir(exist_ok=True)
        measure(root, sys.argv[1], output)
