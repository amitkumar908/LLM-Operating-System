"""Offline production accessibility audit. Run with the installed backend Python."""

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FRONT = ROOT / "os_frontend"
sys.path[:0] = [str(ROOT / "llm-os/tests/smoke"), str(ROOT / "llm-os")]
from verify_phase3 import isolate

SIZES = [
    (320, 568),
    (360, 800),
    (390, 844),
    (412, 915),
    (768, 1024),
    (1024, 768),
    (1280, 720),
    (1366, 768),
    (1440, 900),
    (1536, 864),
    (1920, 1080),
    (2560, 1440),
    (844, 390),
    (568, 320),
]
APPS = ["Assistant", "Files", "Memory", "Tasks", "Approvals", "Settings", "Desktop"]


def run(folder, baseline):
    from phase2 import desktop, new_chat
    from phase705 import button, fixture
    from playwright.sync_api import expect

    docs, app, _ = fixture(folder)
    filename = "क्षेत्र-" + "Research" * 18 + ".md"
    (docs / filename).write_text("# Survey\nनमस्ते · reviewed 📝", encoding="utf8")
    report = {
        "axe": {},
        "matrix": {},
        "accessibility_tree": {},
        "metrics": {},
        "errors": [],
    }
    label = "before" if baseline else "after"
    with desktop(app) as p:
        p.set_default_timeout(6000)
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on(
            "console",
            lambda m: (
                errors.append(m.text) if "ResizeObserver loop" in m.text else None
            ),
        )
        cdp = p.context.new_cdp_session(p)
        cdp.send("Performance.enable")

        def metric():
            return {
                r["name"]: r["value"]
                for r in cdp.send("Performance.getMetrics")["metrics"]
            }

        expect(p.get_by_text("Connected", exact=True)).to_be_visible()
        cdp.send("HeapProfiler.collectGarbage")
        timing = report["metrics"]
        timing["idle_heap"] = cdp.send("Runtime.getHeapUsage")["usedSize"]
        timing["fcp_ms"] = p.evaluate(
            "performance.getEntriesByName('first-contentful-paint')[0].startTime"
        )
        reads = []
        p.on("request", lambda req: reads.append(req.resource_type))
        start = metric()
        p.wait_for_timeout(16000)
        timing["idle_task_ms_16s"] = round(
            1000 * (metric()["TaskDuration"] - start["TaskDuration"]), 2
        )
        timing["idle_requests_16s"] = len(reads)

        def scan(name):
            if not p.evaluate("!!window.axe"):
                p.add_script_tag(path=str(FRONT / "node_modules/axe-core/axe.min.js"))
            result = p.evaluate("""async () => {
                const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}});
                return {violations:r.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>({target:n.target,why:n.failureSummary})).slice(0,10)})),
                  incomplete:r.incomplete.map(v=>v.id),manualReview:r.incomplete.flatMap(v=>v.nodes.map(n=>{
                    const el=document.querySelector(n.target[0]);
                    let surface=el;
                    while(surface && getComputedStyle(surface).backgroundColor==='rgba(0, 0, 0, 0)' &&
                        getComputedStyle(surface).backgroundImage==='none')surface=surface.parentElement;
                    return {id:v.id,target:n.target,why:n.failureSummary,fg:el && getComputedStyle(el).color,
                        bg:surface && getComputedStyle(surface).backgroundColor,
                        textured:!!surface && getComputedStyle(surface).backgroundImage!=='none'}
                  })),passes:r.passes.length}
            }""")
            report["axe"][name] = result
            nodes = cdp.send("Accessibility.getFullAXTree")["nodes"]
            report["accessibility_tree"][name] = [
                [n["role"]["value"], n.get("name", {}).get("value", "")]
                for n in nodes
                if not n["ignored"]
                and n["role"]["value"]
                in {
                    "heading",
                    "main",
                    "navigation",
                    "dialog",
                    "alert",
                    "status",
                    "complementary",
                    "banner",
                }
            ]

        p.reload()
        scan("pairing")
        p.get_by_label("Pairing code").fill(app.state.sessions.code)
        button(p, "Open workspace").click()
        expect(p.get_by_text("Connected", exact=True)).to_be_visible()

        def nav(name):
            rail = p.get_by_role("navigation", name="Applications", exact=True)
            if not rail.is_visible():
                button(p, "Open navigation").click()
                rail = p.get_by_role(
                    "navigation", name="Mobile applications", exact=True
                )
            button(rail, name).press("Enter")
            expect(p.get_by_role("main", name=name, exact=True)).to_be_visible()

        new_chat(p, "नोट्स " + "LongTitle" * 12)
        entry = p.get_by_label("Message", exact=True)
        entry.fill("Field report")
        entry.press("Enter")
        expect(p.locator(".run-state")).to_contain_text("completed")
        p.set_viewport_size({"width": 1366, "height": 768})
        for theme in ("light", "dark"):
            p.emulate_media(color_scheme=theme)
            if not baseline:
                contrast = p.evaluate("""() => {
                    const probe=document.createElement('span');
                    document.querySelector('.workbench').append(probe);
                    const ctx=document.createElement('canvas').getContext('2d');
                    function luminance(token){
                        probe.style.color='var(--'+token+')';
                        ctx.fillStyle=getComputedStyle(probe).color;
                        ctx.fillRect(0,0,1,1);
                        const rgb=Array.from(ctx.getImageData(0,0,1,1).data).slice(0,3).map(n=>{
                            const x=n/255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4});
                        return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722;
                    }
                    const pairs=[['ink','surface'],['secondary','surface'],['muted','rail-bg'],['action','selected'],
                        ['surface','identity'],['citation','surface'],['error','surface'],['success','surface'],
                        ['warning','surface'],['disabled-text','disabled'],['border','surface'],['focus','surface'],
                        ['focus','surface-secondary'],['focus','rail-bg']];
                    const rows=pairs.map(([fg,bg])=>{
                        const a=luminance(fg),b=luminance(bg);
                        return {fg,bg,ratio:(Math.max(a,b)+.05)/(Math.min(a,b)+.05),minimum:['focus','border'].includes(fg)?3:4.5};
                    });
                    probe.remove();
                    return rows;
                }""")
                report.setdefault("contrast", {})[theme] = contrast
            for name in APPS:
                nav(name)
                if name == "Files":
                    expect(p.get_by_title(filename, exact=True)).to_be_visible()
                if name == "Memory":
                    expect(button(p, "Add memory")).to_be_visible()
                if name == "Approvals":
                    expect(
                        p.get_by_text("No matching records.", exact=True)
                    ).to_be_visible()
                if name == "Settings":
                    expect(
                        p.get_by_role("navigation", name="Settings sections")
                    ).to_be_visible()
                scan(theme + "-" + name)
        p.emulate_media(color_scheme="light")
        nav("Assistant")
        for trigger, name in [
            ("Manage conversations", "Manage conversations"),
            ("Command palette", "Application launcher"),
            ("Getting started", "Getting started"),
        ]:
            button(p, trigger).press("Enter")
            expect(p.get_by_role("dialog", name=name)).to_be_visible()
            scan(name)
            p.keyboard.press("Escape")
        p.get_by_title("Notification Center").click()
        expect(p.get_by_role("dialog", name="Notification Center")).to_be_visible()
        scan("notifications")
        p.keyboard.press("Escape")
        for name in APPS:
            p.set_viewport_size({"width": 1366, "height": 768})
            nav(name)
            results = []
            for width, height in SIZES:
                p.set_viewport_size({"width": width, "height": height})
                p.evaluate(
                    "new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
                )
                results.append(
                    p.evaluate("""() => ({width:innerWidth,height:innerHeight,overflow:document.documentElement.scrollWidth-innerWidth,
                    mainHeight:Math.round(document.querySelector('main').getBoundingClientRect().height),
                    clipped:[...document.querySelectorAll('main button,main input,main select,main textarea')].filter(e=>{
                      const b=e.getBoundingClientRect();return b.width && b.right>innerWidth+1 && !e.closest('.ww-taskbar-left,.message-table,.task-tabs')
                    }).slice(0,6).map(e=>e.getAttribute('aria-label')||e.textContent.slice(0,28))})""")
                )
                if name == "Files" and width == 320:
                    p.screenshot(path=str(HERE / (label + "-files-320.png")))
                if name == "Memory" and width == 320:
                    p.screenshot(path=str(HERE / (label + "-memory-320.png")))
            report["matrix"][name] = results
        nav("Assistant")
        p.set_viewport_size({"width": 390, "height": 844})
        button(p, "Open navigation").press("Space")
        scan("drawer")
        p.screenshot(path=str(HERE / (label + "-drawer-390.png")))
        p.keyboard.press("Escape")
        p.set_viewport_size({"width": 1366, "height": 768})
        winid = cdp.send("Runtime.evaluate", {"expression": "window"})["result"][
            "objectId"
        ]

        def listeners():
            return len(
                cdp.send("DOMDebugger.getEventListeners", {"objectId": winid})[
                    "listeners"
                ]
            )

        before = metric()
        registered = listeners()
        at = time.perf_counter()
        for width, height in SIZES * 2:
            p.set_viewport_size({"width": width, "height": height})
            p.evaluate("new Promise(r=>requestAnimationFrame(r))")
        after = metric()
        timing.update(
            resize_count=2 * len(SIZES),
            resize_wall_ms=round((time.perf_counter() - at) * 1000, 1),
            layout_count=after["LayoutCount"] - before["LayoutCount"],
            layout_ms=round(
                1000 * (after["LayoutDuration"] - before["LayoutDuration"]), 2
            ),
            window_listeners=[registered, listeners()],
        )
        if not baseline:
            report["control_access"] = {}
            for name in APPS:
                p.set_viewport_size({"width": 1366, "height": 768})
                nav(name)
                surfaces = []
                for width, height in SIZES:
                    p.set_viewport_size({"width": width, "height": height})
                    surfaces.append(
                        p.evaluate("""() => {
                        const misses=[];let checked=0;
                        for(const el of document.querySelectorAll('main button,main input,main textarea,main select,main summary')){
                            if(!el.checkVisibility() || el.disabled || !el.getClientRects().length)continue;
                            el.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'});
                            const b=el.getBoundingClientRect(),x=b.left+b.width/2,y=b.top+b.height/2;
                            if(!b.width || !b.height)continue;
                            checked++;
                            if(!el.contains(document.elementFromPoint(x,y)))misses.push(el.getAttribute('aria-label') || el.title || el.textContent.slice(0,32));
                        }
                        return {width:innerWidth,height:innerHeight,checked,misses}
                    }""")
                    )
                report["control_access"][name] = surfaces
            p.set_viewport_size({"width": 390, "height": 844})
            nav("Memory")
            button(p, "Add memory").press("Enter")
            expect(p.get_by_label("Memory content")).to_be_focused()
            p.screenshot(path=str(HERE / "after-memory-editor-focus.png"))
        report["errors"] = errors
        report["entry_assets"] = p.evaluate("""[
            document.querySelector('script[type=module][src]').getAttribute('src'),
            document.querySelector('link[rel=stylesheet]').getAttribute('href')
        ]""")
        report["bundles"] = {
            asset.suffix: asset.stat().st_size
            for name in report["entry_assets"]
            for asset in [FRONT / "dist" / name.lstrip("/")]
        }
    (HERE / (label + ".json")).write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    print(label, report["metrics"])
    print(
        "Violations",
        {
            k: [v["id"] for v in s["violations"]]
            for k, s in report["axe"].items()
            if s["violations"]
        },
    )
    print(
        "Reflow",
        {
            k: [x for x in s if x["overflow"] or x["clipped"]]
            for k, s in report["matrix"].items()
            if any(x["overflow"] or x["clipped"] for x in s)
        },
    )
    if not baseline:
        assert all(
            row["ratio"] >= row["minimum"]
            for rows in report["contrast"].values()
            for row in rows
        )
        assert not errors
        assert not any(s["violations"] for s in report["axe"].values())
        assert all(
            not x["overflow"] and not x["clipped"]
            for s in report["matrix"].values()
            for x in s
        )
        assert all(
            not row["misses"]
            for app in report["control_access"].values()
            for row in app
        ), "Occluded action; see after.json"
        assert registered == timing["window_listeners"][1]


def manual(folder):
    """Serve the same build and fixture provider for a person using assistive technology."""
    from fastapi.staticfiles import StaticFiles
    from phase2 import create_app, serve
    from phase705 import fixture

    _, fixture_app, _ = fixture(folder)
    app = create_app(
        rehearsal=True,
        local_provider=fixture_app.state.local_provider,
        history_directory=folder / "manual-history",
    )
    app.mount("/", StaticFiles(directory=FRONT / "dist", html=True))
    with serve(app) as origin:
        (app.state.workspace / "west.md").write_text(
            "The Spruce audit deadline is Friday.", encoding="utf8"
        )
        print(
            "Open",
            origin,
            "in a private Chrome window. One-use pairing code:",
            app.state.sessions.code,
        )
        input("Press Enter in this terminal after finishing the manual review. ")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument(
        "--manual",
        action="store_true",
        help="Serve a disposable local workspace for a human examiner",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="phase713-") as tmp:
        profile = Path(tmp)
        isolate(profile, allow_children=True)
        if args.manual:
            manual(profile)
        else:
            run(profile, args.baseline)
