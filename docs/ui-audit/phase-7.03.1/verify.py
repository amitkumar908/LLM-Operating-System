"""Exercise the real bundled desktop with disposable workspace data and a local fixture."""
import asyncio
import gzip
import json
import runpy
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from capture import BACK, FRONT, button
from render import sheet

base = runpy.run_path(str(HERE.parent/"phase-7.02/verify.py"))
sizes, contrast = base["SIZES"], base["contrast"]
sizes = [*sizes, (360,800)]
report = {"layouts": [], "samples": [], "contrast": {}, "sessions": []}


@contextmanager
def session(browser, origin, name):
    with browser.new_context(viewport={"width":1536,"height":864},service_workers="block") as ctx:
        stats = {"name":name,"requests":0,"external":0,"errors":0,"console":[],"failures":[],"http":[]}
        def route(r):
            stats["requests"] += 1
            if urlsplit(r.request.url).netloc == urlsplit(origin).netloc:
                r.continue_()
            else:
                stats["external"]+=1
                r.abort()
        ctx.route("**/*",route)
        p=ctx.new_page()
        p.set_default_timeout(12000)
        def console(m):
            if m.type=="error": stats["console"].append(m.text.split(":",1)[0][:75])
        def error(_):
            stats["errors"]+=1
        p.on("console",console)
        p.on("pageerror",error)
        p.on("response",lambda r: stats["http"].append(r.status) if r.status>=400 else None)
        p.on("requestfailed",lambda r:stats["failures"].append([urlsplit(r.url).path,r.failure]))
        p.goto(origin)
        yield p
        report["sessions"].append(stats)
        assert not stats["external"] and not stats["errors"],stats
        if name=="deleted chat":
            assert stats["http"]==[404] and len(stats["console"])==1,stats
        elif name!="disconnection":
            assert not stats["console"] and not stats["http"],stats
            assert all(reason=="net::ERR_ABORTED" for _,reason in stats["failures"]),stats


def pair(p, app):
    app.state.sessions.issue_code()
    p.get_by_label("Pairing code").fill(app.state.sessions.code)
    button(p,"Open workspace").click()
    p.get_by_role("main",name="Assistant").wait_for()


def nav(p, name):
    if button(p,"Open navigation").is_visible():
        button(p,"Open navigation").click()
        p.get_by_role("dialog",name="Workspace navigation").get_by_role("button",name=name,exact=True).click()
    else:
        p.get_by_role("navigation",name="Applications",exact=True).get_by_role("button",name=name,exact=True).click()


def shot(p, name):
    assert not p.locator("input[type=password]").count()
    assert ":\\" not in p.locator("body").inner_text()
    if "--workflows-only" not in sys.argv:
        p.screenshot(path=HERE/(name+".png"),animations="disabled")


def workload(browser, origin, app, filename):
    with session(browser,origin,"shell workflows") as p:
        p.get_by_label("Appearance").select_option("light")
        pair(p,app)
        p.get_by_text("Model ready",exact=True).wait_for()
        p.get_by_text("Start a conversation",exact=True).wait_for()
        shot(p,"03-assistant-empty")
        assert not app.state.history.conversations()
        from phase2 import new_chat
        for title in ("Field equipment checklist","Coastline mapping","Transect notes"):
            new_chat(p,title)
        button(p,"New chat").click()
        p.get_by_label("Conversation title").fill("Harbor survey")
        shot(p,"05-new-chat")
        button(p,"Create chat").click()
        p.get_by_role("heading",name="Harbor survey",exact=True).wait_for()
        p.get_by_text("Your conversation starts here.").wait_for()
        cid=p.get_by_label("Conversation",exact=True).input_value()
        assert cid
        entry=p.get_by_label("Message",exact=True)
        entry.fill("Summarize the field plan.")
        entry.press("Shift+Enter")
        entry.press("End")
        entry.press("Backspace")
        assert entry.input_value()=="Summarize the field plan."
        entry.evaluate("""el=>el.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',isComposing:true,bubbles:true}))""")
        assert not app.state.history.export(cid)["runs"]
        shot(p,"06-composer")
        entry.press("Enter")
        answer="Meet at the west entrance before heading to the shoreline. Bring the field kit and the transect notes.\n\nThe survey schedule is in the workspace. Turn on Documents to check the date against the field record."
        p.get_by_text(answer.split("\n\n")[0],exact=True).wait_for()
        shot(p,"01-desktop-light")
        button(p,"Collapse navigation").click()
        shot(p,"12-collapsed-sidebar")
        button(p,"Expand navigation").click()
        nav(p,"Files")
        p.get_by_text(filename,exact=True).wait_for()
        shot(p,"files")
        p.get_by_text(filename,exact=True).click()
        p.locator(".fileviewer-code").wait_for()
        shot(p,"file-preview")
        nav(p,"Assistant")
        assert p.get_by_text(answer.split("\n\n")[0],exact=True).is_visible()
        assert p.get_by_label("Conversation",exact=True).input_value()==cid
        button(p,"Documents").click()
        button(p,"Index a document").click()
        p.locator(".doc-picker datalist option").first.wait_for(state="attached")
        assert filename in p.locator(".doc-picker datalist option").evaluate_all("options=>options.map(o=>o.value)")
        p.get_by_label("Document relative path").fill(filename)
        shot(p,"07-document-picker")
        button(p,"Index document").click()
        p.get_by_text("Document indexed",exact=False).wait_for()
        shot(p,"08-document-mode")
        entry.fill("When does the Harbor survey take place?")
        entry.press("Enter")
        link=button(p,filename+" · Line 1")
        link.wait_for()
        shot(p,"04-assistant-conversation")
        link.click()
        block=p.locator(".source-excerpt blockquote")
        assert block.inner_text()=="The Harbor survey takes place on Friday."
        shot(p,"09-source-evidence")
        report["contrast"]["light excerpt"]=contrast(p,".source-excerpt blockquote")
        report["contrast"]["light active navigation"]=contrast(p,".destination[aria-current=page]")
        p.keyboard.press("Escape")
        assert link.evaluate("e=>document.activeElement===e")
        link.click()
        button(p,"Open document").click()
        assert p.locator(".fileviewer-code").inner_text()=="The Harbor survey takes place on Friday."
        recent=p.get_by_role("navigation",name="Applications",exact=True)
        recent.get_by_role("button",name="Transect notes").click()
        recent.get_by_role("button",name="Harbor survey").click()
        assert p.get_by_label("Conversation",exact=True).input_value()==cid
        link.wait_for()
        shot(p,"10-conversation-history")
        nav(p,"Settings")
        p.get_by_label("Appearance").select_option("dark")
        nav(p,"Assistant")
        link.click()
        report["contrast"]["dark excerpt"]=contrast(p,".source-excerpt blockquote")
        report["contrast"]["dark active navigation"]=contrast(p,".destination[aria-current=page]")
        shot(p,"02-desktop-dark")
        button(p,"Close source").click()
        nav(p,"Settings")
        p.get_by_label("Appearance").select_option("light")
        nav(p,"Files")
        assert p.locator(".fileviewer-code").is_visible()
        nav(p,"Assistant")
        mode=button(p,"Documents")
        if mode.get_attribute("aria-pressed")=="true": mode.click()
        entry.fill("Wait for archive review")
        entry.press("Enter")
        p.get_by_text("· running",exact=False).wait_for()
        button(p,"Cancel run").wait_for()
        shot(p,"11-active-task")
        nav(p,"Tasks")
        p.get_by_text("Execution details",exact=True).click()
        shot(p,"20-execution-details")
        nav(p,"Files")
        nav(p,"Assistant")
        p.get_by_text("· running",exact=False).wait_for()
        button(p,"Cancel run").click()
        p.get_by_text("· cancelled",exact=False).wait_for()
        p.reload()
        p.get_by_label("Pairing code").wait_for()
        pair(p,app)
        p.get_by_text("· cancelled",exact=False).wait_for()
        assert p.get_by_label("Conversation",exact=True).input_value()==cid
        assert len(app.state.history.conversations())==4
        assert len(app.state.history.export(cid)["runs"])==3
        assert p.get_by_text(answer.split("\n\n")[0],exact=True).is_visible()
        for w,h in sizes:
            p.set_viewport_size({"width":w,"height":h})
            nav(p,"Assistant")
            bounds=p.evaluate("""() => {
              const controls=[...document.querySelectorAll('button,select,textarea,input')].filter(e=>e.offsetWidth);
              return {width:document.documentElement.scrollWidth, outside:controls.filter(e=>{
                const r=e.getBoundingClientRect();return r.left < -1 || r.right>innerWidth+1}).map(e=>e.tagName),
                composer:document.querySelector('.saved-composer textarea').getBoundingClientRect().bottom};
            }""")
            assert bounds["width"]<=w+1 and not bounds["outside"] and bounds["composer"]<=h+1,(w,bounds)
            report["layouts"].append([w,h,bounds])
            if w==1366: shot(p,"14-laptop-1366")
            if w==768:
                if button(p,"Collapse navigation").is_visible(): button(p,"Collapse navigation").click()
                shot(p,"15-tablet")
            if w==390:
                shot(p,"16-mobile")
                button(p,"Open navigation").focus()
                p.keyboard.press("Enter")
                p.keyboard.press("Escape")
                assert button(p,"Open navigation").evaluate("e=>e===document.activeElement")
                nav(p,"Approvals")
                button(p,"Actions").click()
                p.keyboard.press("Escape")
                assert button(p,"Actions").evaluate("e=>e===document.activeElement")
                nav(p,"Assistant")
                button(p,"Documents").click()
                entry.fill("When does the Harbor survey take place?")
                entry.press("Enter")
                link.click()
                p.get_by_role("dialog",name="Source evidence").wait_for()
                p.keyboard.press("Escape")
                assert link.evaluate("e=>e===document.activeElement")
            if w==360: shot(p,"17-mobile-360")
        p.set_viewport_size({"width":1366,"height":768})
        nav(p,"Files")
        p.get_by_role("button",name="Files",exact=True).focus()
        p.keyboard.press("Shift+Tab")
        p.keyboard.press("Enter")
        p.get_by_role("main",name="Assistant").wait_for()
        p.get_by_role("heading", name="Harbor survey", exact=True).wait_for()
        p.get_by_text(answer.split("\n\n")[0],exact=True).wait_for()
        button(p,"Assistant").focus()
        p.keyboard.press("Tab")
        p.wait_for_function("""() => document.activeElement.getAttribute('aria-label') === 'Files'
            && document.activeElement.matches(':focus-visible')""")
        shot(p,"18-keyboard-focus")
        # Use a separate actual conversation to check a long transcript, code and a table.
        if button(p,"Expand navigation").is_visible(): button(p,"Expand navigation").click()
        recent.get_by_role("button",name="Transect notes").click()
        entry.fill("Summarize our extended observations")
        entry.press("Enter")
        p.get_by_role("table").wait_for()
        p.locator(".message-code").wait_for()
        scroll=p.locator(".transcript")
        scroll.evaluate("el=>el.scrollTop=0")
        p.get_by_text("Observation 0:",exact=False).first.wait_for()
        nav(p,"Files")
        nav(p,"Assistant")
        assert scroll.evaluate("el=>el.scrollTop")<2
        scroll.evaluate("el=>el.scrollTop=el.scrollHeight")
        code=p.locator(".message-code").bounding_box()
        assert code["y"]+code["height"] <= p.locator(".saved-composer").bounding_box()["y"]+1
        p.emulate_media(reduced_motion="reduce")
        assert p.evaluate("""() => {
            const style = getComputedStyle(document.activeElement);
            return style.animationName === 'none' && style.transitionDuration === '0s';
        }""")


def measure(browser, origin, app):
    for i in range(5):
        with session(browser,origin,f"cold {i+1}") as p:
            p.get_by_label("Pairing code").wait_for()
            p.wait_for_timeout(350)
            p.wait_for_function("performance.getEntriesByName(\x27first-contentful-paint\x27).length > 0")
            paint=p.evaluate("performance.getEntriesByName('first-contentful-paint')[0].startTime")
            before=p.evaluate("performance.getEntriesByType('resource').map(e=>new URL(e.name).pathname).filter(p=>p.endsWith('.js'))")
            pair(p,app)
            p.wait_for_timeout(500)
            cdp=p.context.new_cdp_session(p)
            cdp.send("Performance.enable")
            def metrics(cdp=cdp):
                return {m["name"]:m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
            a=metrics()
            p.wait_for_timeout(5000)
            b=metrics()
            report["samples"].append({"fcp_ms":paint,"heap_mib":b["JSHeapUsedSize"]/2**20,
                "idle_percent":100*(b["TaskDuration"]-a["TaskDuration"])/(b["Timestamp"]-a["Timestamp"])})
            if i==4:
                def count_health():
                    return p.evaluate("performance.getEntriesByType('resource').filter(e=>new URL(e.name).pathname==='/health').length")
                initial_count=count_health()
                start=metrics()
                p.wait_for_timeout(61000)
                end=metrics()
                report["long_idle"]={"seconds":end["Timestamp"]-start["Timestamp"],
                    "renderer_percent":100*(end["TaskDuration"]-start["TaskDuration"])/(end["Timestamp"]-start["Timestamp"]),
                    "health_requests":count_health()-initial_count}
            def compressed(paths):
                return sum(len(gzip.compress((FRONT/"dist"/path.lstrip("/")).read_bytes())) for path in set(paths))
            report["initial_js_gzip"]=compressed(before)
            after=p.evaluate("performance.getEntriesByType('resource').map(e=>new URL(e.name).pathname)")
            report["paired_js_gzip"]=compressed([path for path in after if path.endswith(".js")])
            report["css_gzip"]=compressed([path for path in after if path.endswith(".css")])
            assert not any(path.endswith((".png",".jpg",".woff2")) for path in after)


def main(root):
    from nanobot.providers.base import LLMProvider, LLMResponse
    from phase2 import StaticFiles, create_app, local_browser, serve
    from playwright.sync_api import sync_playwright
    class Fixture(LLMProvider):
        def get_default_model(self): return "offline-fixture"
        async def chat(self,messages,**kwargs):
            text=messages[-1]["content"]
            if "Summarize our extended observations" in text:
                return LLMResponse("\n\n".join(f"Observation {i}: the field crew recorded the shoreline marker." for i in range(34)) +
                    "\n\n| Station | Direction |\n| --- | --- |\n| Harbor | North |\n\n```text\nSurvey complete\n```")
            if "Wait for archive review" in text: await asyncio.Event().wait()
            if '"documents"' in text:
                doc=json.loads(text)["documents"][0]["text"]
                return LLMResponse(json.dumps({"quotes":[{"source":0,"quote":doc}]}))
            return LLMResponse("Meet at the west entrance before heading to the shoreline. Bring the field kit and the transect notes.\n\nThe survey schedule is in the workspace. Turn on Documents to check the date against the field record.")
    folder=root/"Harbor field station — coastal survey and shoreline observations"
    folder.mkdir()
    (folder/"Field notes").mkdir()
    (folder/"Survey brief.md").write_text("Harbor survey briefing",encoding="utf8")
    filename="Harbor survey schedule — क्षेत्रीय समीक्षा.txt"
    (folder/filename).write_text("The Harbor survey takes place on Friday.",encoding="utf8")
    def application(provider, history='history'):
        app=create_app(workspace=folder,history_directory=root/history,local_provider=provider)
        app.mount("/", StaticFiles(directory=FRONT/"dist",html=True))
        return app
    with sync_playwright() as pw, local_browser(pw) as browser:
        app=application(Fixture())
        with serve(app) as origin:
            workload(browser,origin,app,filename)
            with session(browser,origin,"deleted chat") as p:
                from phase2 import new_chat
                pair(p,app)
                new_chat(p,"Discarded notebook")
                removed=p.get_by_label("Conversation",exact=True).input_value()
                library=p.get_by_role("navigation",name="Applications",exact=True)
                library.get_by_role("button",name="Harbor survey").click()
                app.state.history.change(removed)
                library.get_by_role("button",name="Discarded notebook").click()
                p.get_by_text("The selected conversation is unavailable in this workspace.",exact=False).wait_for()
                p.get_by_role("option",name="Discarded notebook").wait_for(state="detached")
                assert p.get_by_label("Conversation",exact=True).input_value()==""
        if "--workflows-only" not in sys.argv:
            perf=application(Fixture(),"perf-history")
            with serve(perf) as origin:
                measure(browser,origin,perf)
        offline=application(None)
        server=serve(offline)
        origin=server.__enter__()
        try:
            with session(browser,origin,"disconnection") as p:
                pair(p,offline)
                p.get_by_text("Model unavailable",exact=True).wait_for()
                from phase2 import new_chat
                new_chat(p,"Field notes")
                p.get_by_label("Message",exact=True).fill("Resume when the model is available.")
                assert button(p,"Send").is_disabled()
                shot(p,"13-model-unavailable")
                server.__exit__(None,None,None)
                server=None
                p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                p.get_by_text("Connection interrupted",exact=True).wait_for()
                assert button(p,"Send").is_disabled()
                shot(p,"connection-interrupted")
        finally:
            if server is not None: server.__exit__(None,None,None)
        if "--workflows-only" in sys.argv:
            print("Shell workflows passed at", len(report["layouts"]), "sizes, including disconnection and deleted-chat checks.")
            return
        p=browser.new_page()
        p.goto((HERE.parent/"concepts/c.html").as_uri())
        previous=HERE.parent/"phase-7.03"
        for old,new,slug in [("01-desktop-light","01-desktop-light","desktop"),("07-source-context-panel","09-source-evidence","source"),("13-mobile-layout","16-mobile","mobile")]:
            p.set_viewport_size({"width":2400,"height":840})
            images=[("Phase 7.03",previous/(old+".png")),("Phase 7.03.1",HERE/(new+".png"))]
            p.set_content('<body style="margin:0;display:flex;background:#edf1f4;font:26px Segoe UI">' +
                ''.join(f'<figure style="width:50%;margin:20px"><figcaption style="margin-bottom:12px">{label}</figcaption><img style="width:100%;height:740px;object-fit:contain" src="{path.as_uri()}"></figure>' for label,path in images))
            p.evaluate("Promise.all([...document.images].map(i=>i.decode()))")
            p.screenshot(path=HERE/("compare-"+slug+".png"))
        sheet(p,HERE,sorted(HERE.glob("[0-9][0-9]-*.png")),"contact-sheet.png",2400,420)
    (HERE/"measurements.json").write_text(json.dumps(report,indent=2),encoding="utf8")

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="p703-") as tmp:
        root=Path(tmp)
        runpy.run_path(str(BACK/"tests/smoke/verify_phase3.py"))["isolate"](root/"profile",True)
        main(root)
