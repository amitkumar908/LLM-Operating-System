"""Phase 7.01 evidence capture. Run from the repo using its existing Windows Python."""
import asyncio
import gzip
import json
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BACK = ROOT / "llm-os"
FRONT = ROOT / "os_frontend"
OUT = HERE / "before"
OUT.mkdir(exist_ok=True)
sys.path[:0] = [str(BACK), str(BACK / "tests"), str(BACK / "tests/smoke")]
record = {"sizes": [], "captures": [], "profiles": {}}

def snap(p, name):
    visible = p.locator("body").inner_text()
    assert not re.search(r"[A-Za-z]:[\\/]|Bearer [\w.-]+",visible), "Private path in capture"
    p.screenshot(path=OUT/(name+".png"), mask=[p.locator('input[type=password]')], mask_color="#667789")
    record["captures"].append(name)

def button(p, name):
    return p.get_by_role("button", name=name, exact=True)

def open_app(p, name):
    button(p,"workspace").click()
    p.locator(".apps-panel").get_by_text(name,exact=True).click()

def pair(p, app):
    app.state.sessions.issue_code()
    p.get_by_label("Pairing code").fill(app.state.sessions.code)
    button(p,"Open workspace").click()
    button(p,"workspace").wait_for()

@contextmanager
def view(browser, origin, label):
    with browser.new_context(viewport={"width":1536,"height":864},service_workers="block") as ctx:
        stats={"requests":Counter(),"page_errors":0,"console_errors":0,"off_origin":0}
        def route(r):
            if urlsplit(r.request.url).netloc==urlsplit(origin).netloc:
                stats["requests"][r.request.resource_type]+=1
                r.continue_()
            else:
                stats["off_origin"]+=1
                r.abort()
        ctx.route("**/*",route)
        page=ctx.new_page()
        page.set_default_timeout(6500)
        def count(k):
            stats[k]+=1
        page.on("pageerror",lambda e:count("page_errors"))
        page.on("console",lambda m:count("console_errors") if m.type=="error" else None)
        page.goto(origin)
        page.get_by_label("Pairing code").wait_for()
        yield page
        record["profiles"][label]=stats
        assert stats["off_origin"]==0

def screenshot_layout(p):
    sizes=[(1920,1080),(1536,864),(1366,768),(1280,720),(1024,768),(768,1024),(390,844)]
    for w,h in sizes:
        p.set_viewport_size({"width":w,"height":h})
        p.wait_for_timeout(100)
        result=p.evaluate("""() => {
          const rect=s=>{const r=document.querySelector(s)?.getBoundingClientRect(); return r?[r.x,r.y,r.right,r.bottom].map(Math.round):null};
          const controls=[...document.querySelectorAll('button,input,textarea,select')].filter(x=>x.offsetWidth&&x.offsetHeight);
          return {window:rect('.window'), composer:rect('.window textarea'),actions:rect('.ww-taskbar-right button'),launcher:rect('.hero-btn'),
          root_scroll_width:document.documentElement.scrollWidth, controls_outside:controls.filter(x=>{let b=x.getBoundingClientRect();return b.left<0||b.right>innerWidth||b.top<0||b.bottom>innerHeight}).length};
        }""")
        record["sizes"].append({"w":w,"h":h,**result})
        snap(p,f"layout-{w}x{h}")
    p.set_viewport_size({"width":1536,"height":864})

def main(root):
    import httpx
    from nanobot.providers.base import LLMProvider, LLMResponse
    from phase2 import (
        Config,
        StaticFiles,
        create_app,
        load_config,
        local_browser,
        save_config,
        serve,
    )
    from playwright.sync_api import sync_playwright
    class Fixture(LLMProvider):
        def get_default_model(self):
            return "offline-fixture"
        async def chat(self,messages,**kwargs):
            text=messages[-1]["content"]
            if "Wait for the archive review" in text:
                await asyncio.Event().wait()
            if '"documents"' in text:
                doc=json.loads(text)["documents"][0]["text"]
                return LLMResponse(json.dumps({"quotes":[{"source":0,"quote":doc}]}))
            await asyncio.sleep(.65)
            return LLMResponse("The Harbor survey is ready for review. The field team has prepared the schedule and meeting notes.")
    docs=root/"documents"
    (docs/"Field notes").mkdir(parents=True)
    (docs/"Field notes"/"Meeting.txt").write_text("Harbor field review\n\nBring the survey checklist and meet the records team at the west entrance.",encoding="utf8")
    (docs/"Schedule.txt").write_text("The Harbor survey takes place on Friday.",encoding="utf8")
    (docs/"Empty folder").mkdir()
    app=create_app(workspace=docs,history_directory=root/"history",local_provider=Fixture())
    def mount(a):
        a.mount("/",StaticFiles(directory=FRONT/"dist",html=True))
        return a
    with sync_playwright() as pw, local_browser(pw) as browser:
        node=subprocess.check_output([shutil.which("node"),"-p","process.execPath"],text=True).strip()
        with serve(app,8000):
            dev=subprocess.Popen([node,str(FRONT/"node_modules/vite/bin/vite.js")],cwd=FRONT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            origin="http://127.0.0.1:5173"
            try:
                with httpx.Client(trust_env=False) as probe:
                    for _ in range(100):
                        if dev.poll() is not None: raise RuntimeError("Vite failed to start")
                        try:
                            if probe.get(origin).is_success: break
                        except httpx.ConnectError: time.sleep(.1)
                    else: raise RuntimeError("Vite not ready")
                with view(browser,origin,"development") as p:
                    snap(p,"01-startup-pairing")
                    pair(p,app)
                    snap(p,"02-desktop")
                    button(p,"workspace").click()
                    p.locator(".apps-panel").get_by_text("Terminal",exact=True).wait_for()
                    p.wait_for_timeout(400)
                    snap(p,"03-launcher")
                    p.locator(".apps-panel").get_by_text("Field notes",exact=True).click()
                    p.get_by_text("Meeting.txt",exact=True).wait_for()
                    snap(p,"04-file-explorer")
                    p.get_by_text("Meeting.txt",exact=True).click()
                    p.get_by_text("Harbor field review",exact=False).last.wait_for()
                    snap(p,"05-file-preview")
                    while p.locator(".window:visible").count(): p.locator('.window:visible button[title=Close]').last.click()
                    open_app(p,"Empty folder")
                    snap(p,"06-empty-folder")
                    p.locator('.window button[title=Close]').click()
                    chat=p.get_by_placeholder("Ask something")
                    chat.fill("Summarize the Harbor preparation.")
                    chat.press("Enter")
                    snap(p,"07-quick-chat-loading")
                    p.get_by_text("The Harbor survey is ready for review.",exact=False).last.wait_for()
                    snap(p,"08-quick-chat")
                    p.get_by_title("Minimize",exact=True).click()
                    p.get_by_title("Expand",exact=True).click()
                    p.get_by_title("Close panel",exact=True).click()
                    open_app(p,"Terminal")
                    button(p,"New saved conversation").wait_for()
                    snap(p,"09-terminal-temporary")
                    p.once("dialog",lambda d:d.accept("Harbor survey"))
                    button(p,"New saved conversation").click()
                    p.get_by_role("option",name="Harbor survey").wait_for(state="attached")
                    snap(p,"10-saved-empty")
                    entry=p.get_by_placeholder("Enter prompt (Shift+Enter for newline)")
                    entry.fill("Wait for the archive review")
                    entry.press("Enter")
                    p.get_by_text("· running",exact=False).wait_for()
                    p.get_by_text("Progress events").click()
                    snap(p,"11-run-progress")
                    button(p,"Cancel run").click()
                    p.get_by_text("· cancelled",exact=False).wait_for()
                    snap(p,"12-cancelled")
                    p.get_by_label("Answer from indexed documents").check()
                    p.get_by_label("Document relative path").fill("Schedule.txt")
                    button(p,"Index document").click()
                    p.get_by_text("Document indexed",exact=False).wait_for()
                    entry.fill("When does the Harbor survey take place?")
                    entry.press("Enter")
                    button(p,"Open source 1").wait_for()
                    p.locator('.window button[title=Maximize]').click()
                    p.get_by_text("The Harbor survey takes place on Friday.",exact=False).first.wait_for()
                    snap(p,"13-grounded-answer")
                    button(p,"Open source 1").click()
                    p.get_by_text("Schedule.txt\nThe Harbor survey takes place on Friday.",exact=True).wait_for()
                    snap(p,"14-source")
                    record["source_style"]=p.locator(".terminal pre").last.evaluate("""e=>{let chain=[];for(let x=e;x;x=x.parentElement){let s=getComputedStyle(x);chain.push([x.tagName,s.color,s.backgroundColor])}return chain}""")
                    p.locator('.window button[title=Restore]').click()
                    p.locator('.window button[title=Minimize]').click()
                    p.locator(".ww-task-pill").filter(has_text="Terminal").click()
                    # Test restoring a saved conversation after a real reload and fresh pairing.
                    p.reload()
                    pair(p,app)
                    open_app(p,"Terminal")
                    p.get_by_text("The Harbor survey takes place on Friday.",exact=False).first.wait_for()
                    snap(p,"15-restored-history")
                    screenshot_layout(p)
                    p.locator(".ww-settings-btn").click()
                    p.get_by_text("Settings are unavailable",exact=False).wait_for()
                    snap(p,"16-read-only-settings-error")
                    bar=p.locator(".window").last.locator(".win-titlebar").bounding_box()
                    x,y=bar["x"]+90,bar["y"]+12
                    p.mouse.move(x,y)
                    p.mouse.down()
                    p.mouse.move(x+240,y+100,steps=6)
                    p.mouse.up()
                    snap(p,"17-multiple-windows")
                    # Keyboard observations, without logging any entered text.
                    p.keyboard.press("Escape")
                    record["escape_windows_remaining"]=p.locator(".window").count()
                    record["styles"]=p.evaluate("""() => Object.fromEntries(['.hero-title','.hero-sub','.ww-task-pill','.ww-clock-time','.terminal-input'].map(s=>{let z=getComputedStyle(document.querySelector(s));return [s,[z.fontSize,z.fontFamily,z.color,z.backgroundColor]]}))""")
            finally:
                dev.terminate()
                dev.wait(timeout=10)
        rehearsal=create_app(rehearsal=True)
        with serve(mount(rehearsal)) as origin,view(browser,origin,"rehearsal") as p:
            pair(p,rehearsal)
            button(p,"Actions").click()
            snap(p,"18-actions")
            p.get_by_label("Workspace file").fill("Checklist.txt")
            p.get_by_label("Proposed text").fill("Field checklist\nConfirm the meeting point.")
            button(p,"Preview").click()
            button(p,"Approve").wait_for()
            snap(p,"19-approval-preview")
            button(p,"Approve").click()
            p.get_by_role("status").filter(has_text="applied").wait_for()
            snap(p,"20-approved")
            p.get_by_label("Operation").select_option("edit")
            p.get_by_label("Workspace file").fill("Checklist.txt")
            p.get_by_label("Proposed text").fill("Field checklist\nMove the meeting to the east gate.")
            button(p,"Preview").click()
            button(p,"Reject").wait_for()
            snap(p,"21-edit-before-after")
            button(p,"Reject").click()
            p.get_by_role("status").filter(has_text="reject").wait_for()
            snap(p,"22-rejected")
            assert (rehearsal.state.workspace/"Checklist.txt").read_text().endswith("meeting point.")
            button(p,"Close").click()
        config=Config()
        config.agents.defaults.workspace=str(docs)
        config.agents.defaults.provider="custom"
        config.agents.defaults.model="offline-fixture"
        path=root/"settings.json"
        save_config(config,path)
        configured=create_app(configured=True,config_reader=lambda:load_config(path,strict=True),config_writer=lambda v:save_config(v,path))
        with serve(mount(configured)) as origin,view(browser,origin,"configured") as p:
            pair(p,configured)
            p.locator(".ww-settings-btn").click()
            p.get_by_label("Max Tokens").wait_for()
            snap(p,"23-model-settings")
            p.get_by_label("Max Tokens").fill("2048")
            p.get_by_role("button",name="Save",exact=False).first.click()
            p.get_by_text("Configuration saved.",exact=False).wait_for()
            p.get_by_role("button",name="Hot Reload",exact=False).click()
            p.get_by_text("max_tokens",exact=True).wait_for()
            snap(p,"24-saved-settings")
            for name,n in [("Provider","25-provider"),("Tools","26-tools"),("MCP Servers","27-connectors")]:
                p.locator(".settings-nav-item").filter(has_text=name).click()
                snap(p,n)
        perfapp=create_app(workspace=docs,local_provider=Fixture(),history_directory=root/"perf")
        with serve(mount(perfapp)) as origin,view(browser,origin,"production") as p:
            p.wait_for_timeout(350)
            record["startup"]=p.evaluate("""() => ({paints:performance.getEntriesByType('paint').map(x=>[x.name,x.startTime]),domReady:performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd,resources:performance.getEntriesByType('resource').length})""")
            pair(p,perfapp)
            p.wait_for_timeout(500)
            cdp=p.context.new_cdp_session(p)
            cdp.send("Performance.enable")
            def sample():
                return {m["name"]:m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
            a=sample()
            p.wait_for_timeout(5000)
            b=sample()
            record["idle"]={"seconds":b["Timestamp"]-a["Timestamp"],"main_thread_task_s":b["TaskDuration"]-a["TaskDuration"],"js_heap_mib":b["JSHeapUsedSize"]/2**20,"dom_nodes":b["Nodes"]}
            start=time.perf_counter()
            open_app(p,"Terminal")
            p.get_by_placeholder("Enter prompt (Shift+Enter for newline)").wait_for()
            record["open_terminal_ms"]=(time.perf_counter()-start)*1000
            record["production_resources"]=p.evaluate("""() => performance.getEntriesByType('resource').map(r=>({file:new URL(r.name).pathname.split('/').pop(),bytes:r.encodedBodySize}))""")
    record["bundle"]={f.name:[f.stat().st_size,len(gzip.compress(f.read_bytes()))] for f in (FRONT/"dist/assets").iterdir() if f.is_file()}
    (OUT/"observations.json").write_text(json.dumps(record,indent=2),encoding="utf8")

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="p701-") as temp:
        root=Path(temp)
        runpy.run_path(str(BACK/"tests/smoke/verify_phase3.py"))["isolate"](root/"profile",True)
        main(root)
