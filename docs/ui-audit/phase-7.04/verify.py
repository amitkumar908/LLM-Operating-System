"""Phase 7.04 local production browser checks. Only disposable workspace files are used."""
import asyncio
import json
import runpy
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
previous = runpy.run_path(str(HERE.parent / "phase-7.03.1/verify.py"))
BACK, FRONT = previous["BACK"], previous["FRONT"]
button, pair, nav = previous["button"], previous["pair"], previous["nav"]
results = {}


def launcher(p, term=None):
    button(p, "Open launcher").click()
    dialog = p.get_by_role("dialog", name="Application launcher")
    search = dialog.get_by_label("Search apps and workspace files")
    search.wait_for()
    if term is not None:
        search.fill(term)
        dialog.locator(".launcher-result").first.wait_for()
        search.press("Enter")
        dialog.wait_for(state="hidden")
    return dialog


def window(p, title):
    return p.get_by_role("region", name=title, exact=True)


def contained(p):
    return p.evaluate("""() => {
      const host=document.querySelector('.window-manager').getBoundingClientRect();
      return [...document.querySelectorAll('.window:not([hidden])')].every(w=>{
        const r=w.getBoundingClientRect();
        const controls=[...w.querySelectorAll('.win-controls button')].map(b=>b.getBoundingClientRect());
        return [r,...controls].every(b=>b.left>=host.left-1 && b.right<=host.right+1 &&
          b.top>=host.top-1 && b.bottom<=host.bottom+1);
      }) && document.documentElement.scrollWidth<=innerWidth+1;
    }""")


def drag(p, element, dx, dy):
    r = element.bounding_box()
    x, y = r["x"]+min(30,r["width"]/2), r["y"]+r["height"]/2
    p.mouse.move(x,y)
    p.mouse.down()
    p.mouse.move(x+dx,y+dy,steps=12)
    p.mouse.up()


def work(p, app, title):
    from phase2 import new_chat
    p.evaluate("""() => {
      const tracked=new Set();
      window.activeDesktopObservers=()=>tracked.size;
      window.ResizeObserver=class extends ResizeObserver {
        observe(node,...args){if(node.matches('.window-manager')) tracked.add(this);super.observe(node,...args);}
        disconnect(){tracked.delete(this);super.disconnect();}
      };
    }""")
    io = []
    p.on("request", lambda r: io.append(r.url) if "/workspace/files" in r.url else None)
    new_chat(p, "Window qualification")
    cid = p.get_by_label("Conversation",exact=True).input_value()
    entry = p.get_by_label("Message",exact=True)
    entry.fill("Hold this synthetic task")
    entry.press("Enter")
    p.get_by_text("· running",exact=False).wait_for()
    rid = app.state.history.export(cid)["runs"][0]["id"]
    button(p,"Minimize Assistant").click()
    button(p,"Restore Assistant").wait_for()
    trigger = button(p,"Open launcher")
    assert p.evaluate("activeDesktopObservers()")==1
    trigger.focus()
    p.keyboard.press("l")
    search = p.get_by_label("Search apps and workspace files")
    search.fill("no such tool")
    p.get_by_text("No matches",exact=True).wait_for()
    p.keyboard.press("Escape")
    assert trigger.evaluate("el=>el===document.activeElement")
    dialog = launcher(p)
    dialog.get_by_role("button",name="Assistant Minimized").wait_for()
    dialog.locator(".launcher-result").filter(has_text=title).wait_for()
    p.screenshot(animations="disabled",path=HERE/"launcher.png")
    search.fill("Files")
    search.press("ArrowDown")
    assert p.evaluate("document.activeElement.classList.contains('launcher-result')")
    p.keyboard.press("Enter")
    files = window(p,"Files")
    files.locator(".dir-name").filter(has_text="Field notes").click()
    files.get_by_text("Station marker.txt",exact=True).wait_for()
    old = files.bounding_box()
    drag(p,files.locator(".win-titlebar"),63,35)
    moved=files.bounding_box()
    assert moved["x"]>old["x"]+40 and moved["y"]>old["y"]+20
    drag(p,files.locator(".win-resize-handle"),42,22)
    sized=files.bounding_box()
    assert sized["width"]>moved["width"]+25
    bar=files.locator(".win-titlebar")
    bar.focus()
    bar.press("ArrowLeft")
    bar.press("Shift+ArrowDown")
    floating=files.bounding_box()
    assert floating["x"]==sized["x"]-16 and floating["height"]==sized["height"]+16
    button(files,"Maximize").click()
    assert files.bounding_box()["width"]>floating["width"]
    button(files,"Restore").click()
    assert files.bounding_box()==floating
    button(files,"Snap left").click()
    half=files.bounding_box()
    button(files,"Maximize").click()
    button(files,"Restore").click()
    assert files.bounding_box()==half
    launcher(p,title)
    preview=window(p,title)
    preview.get_by_text("Synthetic long-title preview.",exact=True).wait_for()
    button(preview,"Snap right").click()
    assert contained(p)
    p.screenshot(animations="disabled",path=HERE/"snapped-windows.png")
    reads=len(io)
    for _ in range(3):
        button(preview,"Minimize").click()
        assert files.get_attribute("data-active")=="true"
        button(p,title+" (minimized)").click()
        preview.get_by_text("Synthetic long-title preview.",exact=True).wait_for()
        launcher(p,title)
        assert p.locator(".window").count()==2
    assert len(io)==reads,(reads,io)
    button(files,"Minimize").click()
    button(p,"Files (minimized)").click()
    files.get_by_text("Station marker.txt",exact=True).wait_for()
    assert len(io)==reads
    taskbar=p.get_by_role("group",name="Switch windows")
    taskbar.get_by_role("button",name="Files",exact=True).focus()
    p.keyboard.press("ArrowRight")
    assert p.evaluate("document.activeElement.title") == title
    p.keyboard.press("Enter")
    assert preview.get_attribute("data-active")=="true"

    results["viewports"]=[]
    for w,h in previous["sizes"]:
        p.set_viewport_size({"width":w,"height":h})
        p.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
        assert contained(p),(w,h)
        count=p.locator(".window:visible").count()
        assert count==(1 if p.locator(".window-manager").bounding_box()["width"]<680 else 2)
        results["viewports"].append([w,h,count])
        if w==390:
            p.screenshot(animations="disabled",path=HERE/"compact-window.png")
            taskbar.get_by_role("button",name="Files",exact=True).click()
            files.get_by_text("Station marker.txt",exact=True).wait_for()
            taskbar.get_by_role("button",name=title,exact=True).click()
    p.set_viewport_size({"width":1536,"height":864})
    button(p,"Restore Assistant").click()
    p.wait_for_function("activeDesktopObservers()===0")
    assert p.get_by_label("Conversation",exact=True).input_value()==cid
    assert app.state.history.export(cid)["runs"][0]["id"]==rid
    p.get_by_text("· running",exact=False).wait_for()
    nav(p,"Files")
    nav(p,"Assistant")
    button(p,"Cancel run").click()
    p.get_by_text("· cancelled",exact=False).wait_for()
    assert len(app.state.history.export(cid)["runs"])==1
    nav(p,"Desktop")
    p.wait_for_function("activeDesktopObservers()===1")
    button(preview,"Close").click()
    assert files.get_attribute("data-active")=="true"
    button(files,"Close").click()
    assert trigger.evaluate("el=>el===document.activeElement")
    for _ in range(4):
        launcher(p,"Settings")
        settings=window(p,"Settings")
        settings.get_by_label("Appearance").wait_for()
        button(settings,"Close").click()
        assert not p.locator(".window").count()

    for i in range(10):
        name=f"Notebook {i}.txt"
        launcher(p,name)
        window(p,name).get_by_text("Synthetic sample",exact=True).wait_for()
    before=len(io)
    last=window(p,"Notebook 9.txt")
    cdp=p.context.new_cdp_session(p)
    cdp.send("Performance.enable")
    def metric():
        return {m["name"]:m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
    a=metric()
    drag(p,last.locator(".win-titlebar"),-60,45)
    b=metric()
    cdp.detach()
    assert contained(p) and len(io)==before and p.locator(".window").count()==10
    assert p.evaluate("JSON.parse(localStorage.getItem('llmos.utility-size.FileViewer')).every(Number.isSafeInteger)")
    results["ten_windows"]={"drag_steps":12,"renderer_task_ms":round((b["TaskDuration"]-a["TaskDuration"])*1000,2),
                            "workspace_requests_during_drag":len(io)-before}
    p.reload()
    p.get_by_label("Pairing code").wait_for()
    pair(p,app)
    p.get_by_text("· cancelled",exact=False).wait_for()
    nav(p,"Desktop")
    trigger.wait_for()
    assert not p.locator(".window").count()
    assert len(app.state.history.export(cid)["runs"])==1


def zoom(root, pw, origin, app):
    profile=pw.chromium.launch_persistent_context(user_data_dir=root/"zoom-profile",channel="chrome",no_viewport=True,
        args=["--window-size=1366,768","--disable-background-networking","--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1"])
    try:
        p=profile.pages[0]
        p.goto(origin)
        pair(p,app)
        nav(p,"Desktop")
        launcher(p,"Files")
        window(p,"Files").wait_for()
        original=p.evaluate("devicePixelRatio")
        settings=profile.new_page()
        settings.goto("chrome://settings/appearance")
        settings.evaluate("new Promise(resolve=>chrome.settingsPrivate.setDefaultZoom(2,resolve))")
        p.bring_to_front()
        p.wait_for_function("devicePixelRatio >= "+str(original*1.99))
        p.wait_for_function("document.querySelector('.window').dataset.layout==='compact'")
        assert contained(p)
        button(window(p,"Files"),"Minimize").click()
        button(p,"Files (minimized)").click()
        button(window(p,"Files"),"Close").click()
        results["native_zoom"]=p.evaluate("({width:innerWidth,height:innerHeight,dpr:devicePixelRatio})")
    finally:
        profile.close()


def replacement_and_approval(root, browser):
    from phase2 import StaticFiles, create_app, new_chat, serve
    old=create_app(rehearsal=True,history_directory=root/"rehearsal-history")
    old.mount("/",StaticFiles(directory=FRONT/"dist",html=True))
    with browser.new_context(viewport={"width":1366,"height":768},service_workers="block") as ctx:
        p=ctx.new_page()
        p.set_default_timeout(9000)
        errors=[]
        p.on("pageerror",lambda exc:errors.append(str(exc)))
        with serve(old) as origin:
            port=urlsplit(origin).port
            ctx.route("**/*",lambda r:r.continue_() if urlsplit(r.request.url).netloc==urlsplit(origin).netloc else r.abort())
            (old.state.workspace/"Retired workspace.txt").write_text("Synthetic prior workspace content")
            p.goto(origin)
            pair(p,old)
            new_chat(p,"Prior workspace conversation")
            nav(p,"Desktop")
            launcher(p,"Retired workspace")
            previous_window=window(p,"Retired workspace.txt")
            previous_window.get_by_text("Synthetic prior workspace content").wait_for()
            launcher(p,"Approvals")
            button(p,"Actions").click()
            p.get_by_label("Workspace file").fill("preview-only.txt")
            p.get_by_label("Proposed text").fill("Pending rehearsal only")
            button(p,"Preview").click()
            button(p,"Approve").wait_for()
            p.keyboard.press("l")
            p.keyboard.press("Tab")
            assert p.evaluate("!!document.activeElement.closest('dialog.owner-actions')")
            assert not p.get_by_role("dialog",name="Application launcher").is_visible()
            button(p,"Reject").click()
            p.get_by_role("status").filter(has_text="reject").wait_for()
            assert not (old.state.workspace/"preview-only.txt").exists()
            button(p,"Close").click()
            nav(p,"Desktop")
        p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        p.get_by_text("Connection interrupted",exact=True).wait_for()
        button(previous_window,"Minimize").click()
        button(p,"Retired workspace.txt (minimized)").click()
        previous_window.get_by_text("Synthetic prior workspace content").wait_for()
        replacement=root/"Second workspace"
        replacement.mkdir()
        (replacement/"Current workspace.txt").write_text("Synthetic current workspace content")
        new=create_app(workspace=replacement,history_directory=root/"rehearsal-history")
        new.mount("/",StaticFiles(directory=FRONT/"dist",html=True))
        with serve(new,port=port):
            p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            p.get_by_label("Pairing code").wait_for()
            assert not p.locator(".window").count()
            pair(p,new)
            p.get_by_text("The selected conversation is unavailable in this workspace.",exact=False).wait_for()
            nav(p,"Desktop")
            dialog=launcher(p)
            dialog.get_by_role("button",name="Current workspace.txt").wait_for()
            assert not dialog.get_by_role("button",name="Retired workspace.txt").count()
            assert "Synthetic prior workspace content" not in p.locator("body").inner_text()
            assert not p.locator(".window").count()
        assert not errors,errors
    results["session_edges"]=["pending approval retained keyboard focus and rejection preserved disk",
                              "local minimize and restore during backend outage",
                              "expired bearer unmounted windows","same-origin replacement cleared prior files and selection"]


def main(root):
    from nanobot.providers.base import LLMProvider
    from phase2 import StaticFiles, create_app, local_browser, serve
    from playwright.sync_api import sync_playwright
    class Held(LLMProvider):
        calls=0
        def get_default_model(self): return "offline-fixture"
        async def chat(self,**kwargs):
            self.calls+=1
            await asyncio.Event().wait()
    folder=root/"Survey"
    nested=folder/"Field notes"
    nested.mkdir(parents=True)
    (nested/"Station marker.txt").write_text("Synthetic fixture")
    title="Harbor station mapping notes — "+("shoreline "*7)+"survey.txt"
    (folder/title).write_text("Synthetic long-title preview.")
    for i in range(10): (folder/f"Notebook {i}.txt").write_text("Synthetic sample")
    provider=Held()
    app=create_app(workspace=folder,history_directory=root/"history",local_provider=provider)
    app.mount("/",StaticFiles(directory=FRONT/"dist",html=True))
    with sync_playwright() as pw,local_browser(pw) as browser,serve(app) as origin:
        with previous["session"](browser,origin,"window workflows") as p:
            pair(p,app)
            work(p,app,title)
        assert provider.calls==1
        zoom(root,pw,origin,app)
        replacement_and_approval(root,browser)
    results["browser_sessions"]=previous["report"]["sessions"]
    (HERE/"results.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(results,indent=2))

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="p704-") as directory:
        root=Path(directory)
        runpy.run_path(str(BACK/"tests/smoke/verify_phase3.py"))["isolate"](root/"profile",True)
        if "--workflows-only" in sys.argv:
            HERE=root/"captures"
            HERE.mkdir()
        main(root)
