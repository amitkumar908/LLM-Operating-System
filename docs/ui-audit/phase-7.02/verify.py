"""Repeatable offline Chromium verification against the development showcase and built app."""
import gzip
import json
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from capture import BACK, FRONT, button, open_app, pair
from render import sheet

SIZES = [(1920,1080),(1536,864),(1366,768),(1280,720),(1024,768),(768,1024),(390,844)]
report = {"performance": [], "contrast": {}, "component_layouts": [], "browsers": []}


@contextmanager
def session(browser, origin, path, label):
    with browser.new_context(viewport={"width":1536,"height":864}, service_workers="block") as ctx:
        stats = {"label": label, "requests": 0, "off_origin": 0, "console_errors": 0, "page_errors": 0, "failed_http": []}
        def route(r):
            stats["requests"] += 1
            if urlsplit(r.request.url).netloc == urlsplit(origin).netloc:
                r.continue_()
            else:
                stats["off_origin"] += 1
                r.abort()
        ctx.route("**/*",route)
        p=ctx.new_page()
        def count(k):
            stats[k]+=1
        p.on("console",lambda m:count("console_errors") if m.type=="error" else None)
        p.on("pageerror",lambda e:count("page_errors"))
        p.on("response",lambda r:stats["failed_http"].append(r.status) if r.status>=400 else None)
        p.set_default_timeout(7000)
        p.goto(origin+path)
        yield p
        report["browsers"].append(stats)
        assert not any(stats[k] for k in ["off_origin","console_errors","page_errors","failed_http"]), stats


def snap(p, name, full=False):
    assert not p.locator("input[type=password]").count()
    p.screenshot(path=HERE/(name+".png"),full_page=full)


def contrast(p, selector, prop="color"):
    # Sample the opaque computed background under the text, walking transparent ancestors.
    result=p.locator(selector).first.evaluate("""(el,prop) => {
      const style=getComputedStyle(el), fg=style[prop];
      let bg, n=el;
      while(n){bg=getComputedStyle(n).backgroundColor;if(bg!=='rgba(0, 0, 0, 0)') break;n=n.parentElement;}
      const canvas=document.createElement('canvas').getContext('2d');
      function rgb(s){canvas.fillStyle=s;canvas.fillRect(0,0,1,1);return [...canvas.getImageData(0,0,1,1).data].slice(0,3);}
      const lum=s=>rgb(s).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
      const a=lum(fg),b=lum(bg);
      return {foreground:fg,background:bg,ratio:(Math.max(a,b)+.05)/(Math.min(a,b)+.05)};
    }""",prop)
    assert result["ratio"] >= (3 if prop=="outlineColor" else 4.5), (selector,result)
    return result


def showcase(browser):
    import httpx
    dev=subprocess.Popen([shutil.which("node"),str(FRONT/"node_modules/vite/bin/vite.js"),"--port","5178","--strictPort"],
                         cwd=FRONT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    origin="http://127.0.0.1:5178"
    try:
        with httpx.Client(trust_env=False) as client:
            for _ in range(100):
                if dev.poll() is not None: raise RuntimeError("Vite stopped")
                try:
                    if client.get(origin+"/dev/showcase.html").is_success: break
                except httpx.ConnectError: pass
                time.sleep(.1)
            else: raise RuntimeError("Vite startup timed out")
        with session(browser,origin,"/dev/showcase.html","component showcase") as p:
            appearance=p.get_by_label("Appearance")
            for theme in ["light","dark"]:
                appearance.select_option(theme)
                appearance.focus()
                p.evaluate("window.scrollTo(0,0)")
                snap(p,"showcase-"+theme,True)
                samples={}
                for label,selector in {
                    "primary":"h1","secondary":".sample-meta span","muted":"small","quote":".source-excerpt blockquote",
                    "citation":".citation-link","code":".code-sample","field":"#Controls input","primary button":".ui-button--primary",
                    "disabled":".ui-icon-button:disabled","success":".tone-success","warning":".tone-warning",
                    "error":".tone-error","info":".tone-info","error message":".error-state","selected":".settings-nav-item[aria-current=true]"
                }.items():
                    samples[label]=contrast(p,selector)
                focus=button(p,"Test keyboard focus")
                p.locator(".sample-feedback textarea").focus()
                p.keyboard.press("Tab")
                assert focus.evaluate("e=>document.activeElement===e && e.matches(':focus-visible')")
                samples["focus"]=contrast(p,".sample-feedback button","outlineColor")
                primary=button(p,"Preview note")
                primary.hover()
                samples["hover button"]=contrast(p,".ui-button--primary")
                p.mouse.down()
                samples["active button"]=contrast(p,".ui-button--primary")
                p.mouse.move(0,0)
                p.mouse.up()
                focus.focus()
                p.keyboard.press("Enter")
                p.get_by_text("Keyboard action received.").wait_for()
                report["contrast"][theme]=samples
                if theme=="dark": snap(p,"keyboard-focus")
            p.reload()
            assert appearance.input_value()=="dark"
            sibling=p.context.new_page()
            sibling.goto(origin+"/dev/showcase.html")
            sibling.get_by_label("Appearance").select_option("light")
            p.wait_for_function("document.documentElement.dataset.theme==='light'")
            sibling.close()
            appearance.select_option("system")
            for mode in ["light","dark"]:
                p.emulate_media(color_scheme=mode)
                assert contrast(p,"h1")["foreground"]==report["contrast"][mode]["primary"]["foreground"]
            appearance.select_option("light")
            p.get_by_role("textbox",name="Review note",exact=True).fill("Review the survey schedule.")
            p.get_by_label("Category").select_option("Correction")
            button(p,"Preview note").click()
            assert p.locator("dialog[open]").is_visible()
            snap(p,"dialog")
            p.keyboard.press("Escape")
            assert button(p,"Preview note").evaluate("e=>e===document.activeElement")
            button(p,"Clear note").click()
            p.emulate_media(reduced_motion="reduce")
            assert p.locator(".loading-indicator span").evaluate("e=>getComputedStyle(e).animationName")=="none"
            for w,h in SIZES:
                p.set_viewport_size({"width":w,"height":h})
                p.evaluate("window.scrollTo(0,0)")
                if w in [1366,390]: snap(p,f"components-{w}x{h}",w==390)
                # Stress only the development specimens; do not edit production DOM.
                original=p.locator("figcaption").inner_text()
                p.locator("figcaption").evaluate("(e,s)=>e.textContent=s","सर्वेक्षण_"*35+".txt")
                for selector in ["blockquote",".error-state",".sample-answer"]:
                    p.locator(selector).first.evaluate("e=>{e.dataset.original=e.textContent;e.textContent+=' अभियान'.repeat(140)}")
                dimensions=p.evaluate("""() => ({scroll:document.documentElement.scrollWidth,width:innerWidth,
                    outside:[...document.querySelectorAll('main button,main select,main input,main textarea')].filter(e=>e.offsetWidth&&(e.getBoundingClientRect().right>innerWidth+1||e.getBoundingClientRect().left<0)).length})""")
                assert dimensions["scroll"]<=w+1 and dimensions["outside"]==0,(w,dimensions)
                report["component_layouts"].append([w,h,dimensions])
                p.locator("figcaption").evaluate("(e,s)=>e.textContent=s",original)
                for selector in ["blockquote",".error-state",".sample-answer"]:
                    p.locator(selector).first.evaluate("e=>e.textContent=e.dataset.original")
            p.set_viewport_size({"width":1280,"height":720})
            p.evaluate("document.documentElement.style.zoom='2'")
            assert p.evaluate("""() => [...document.querySelectorAll('main button,main select,main textarea,main input')]
                .filter(e => e.offsetWidth).every(e => {let r=e.getBoundingClientRect(); return r.left>=0 && r.right<=innerWidth+1})""")
            p.locator(".sample-feedback button").focus()
            assert p.locator(".sample-feedback button").is_visible()
    finally:
        dev.terminate()
        dev.wait(timeout=10)


def production(browser, root):
    from nanobot.providers.base import LLMProvider, LLMResponse
    from phase2 import StaticFiles, create_app, serve
    class Fixture(LLMProvider):
        def get_default_model(self):
            return "offline-fixture"
        async def chat(self,messages,**kwargs):
            doc=json.loads(messages[-1]["content"])["documents"][0]["text"]
            return LLMResponse(json.dumps({"quotes":[{"source":0,"quote":doc}]}))
    folder=root/"workspace"
    folder.mkdir()
    (folder/"Schedule.txt").write_text("The Harbor survey takes place on Friday.",encoding="utf8")
    app=create_app(workspace=folder,history_directory=root/"history",local_provider=Fixture())
    app.mount("/",StaticFiles(directory=FRONT/"dist",html=True))
    with serve(app) as origin:
        for i in range(5):
            with session(browser,origin,"/",f"production cold {i+1}") as p:
                p.get_by_label("Pairing code").wait_for()
                p.wait_for_timeout(350)
                fcp=p.evaluate("performance.getEntriesByName('first-contentful-paint')[0].startTime")
                pair(p,app)
                p.wait_for_timeout(500)
                cdp=p.context.new_cdp_session(p)
                cdp.send("Performance.enable")
                def metrics(cdp=cdp):
                    return {m["name"]:m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
                a=metrics()
                p.wait_for_timeout(5000)
                b=metrics()
                report["performance"].append({"fcp_ms":fcp,"heap_mib":b["JSHeapUsedSize"]/2**20,
                    "idle_main_thread_percent":100*(b["TaskDuration"]-a["TaskDuration"])/(b["Timestamp"]-a["Timestamp"])})
        with session(browser,origin,"/","paired workflow") as p:
            p.get_by_label("Appearance").select_option("light")
            pair(p,app)
            snap(p,"desktop")
            open_app(p,"Terminal")
            p.once("dialog",lambda d:d.accept("Harbor survey"))
            button(p,"New saved conversation").click()
            p.get_by_label("Answer from indexed documents").check()
            p.get_by_label("Document relative path").fill("Schedule.txt")
            button(p,"Index document").click()
            p.get_by_text("Document indexed",exact=False).wait_for()
            entry=p.get_by_placeholder("Enter prompt (Shift+Enter for newline)")
            entry.fill("When does the Harbor survey take place?")
            entry.press("Enter")
            button(p,"Open source 1").click()
            block=p.locator(".source-excerpt blockquote")
            assert block.inner_text()=="The Harbor survey takes place on Friday."
            p.locator('button[title=Maximize]').click()
            report["contrast"]["production_light"]=contrast(p,".source-excerpt blockquote")
            snap(p,"citation-after-light")
            p.reload()
            p.get_by_label("Appearance").select_option("dark")
            pair(p,app)
            open_app(p,"Terminal")
            button(p,"Open source 1").click()
            block.wait_for()
            p.locator('button[title=Maximize]').click()
            report["contrast"]["production_dark"]=contrast(p,".source-excerpt blockquote")
            snap(p,"citation-after-dark")
            p.set_viewport_size({"width":1366,"height":768})
            snap(p,"application-laptop")
            p.reload()
            assert p.get_by_label("Appearance").input_value()=="dark"
            pair(p,app)
            open_app(p,"Terminal")
            p.get_by_text("The Harbor survey takes place on Friday.",exact=False).first.wait_for()


def main():
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory(prefix="p702-") as tmp:
        root=Path(tmp)
        runpy.run_path(str(BACK/"tests/smoke/verify_phase3.py"))["isolate"](root/"profile",True)
        from phase2 import local_browser
        with sync_playwright() as pw, local_browser(pw) as browser:
            showcase(browser)
            production(browser,root)
            old=HERE.parent/"before/14-source.png"
            shutil.copyfile(old,HERE/"citation-before.png")
            page=browser.new_page()
            page.goto((HERE.parent/"concepts/c.html").as_uri())
            sheet(page,HERE,[HERE/(s+".png") for s in ["citation-before","citation-after-light","citation-after-dark",
                "showcase-light","showcase-dark","dialog","desktop","application-laptop","components-390x844"]],"comparison.png",1500,240)
            page.close()
    assets=FRONT/"dist/assets"
    report["bundle_gzip"]={f.name:len(gzip.compress(f.read_bytes())) for f in assets.iterdir() if f.suffix in (".js",".css")}
    assert not (FRONT/"dist/dev").exists()
    (HERE/"measurements.json").write_text(json.dumps(report,indent=2),encoding="utf8")


if __name__=="__main__":
    main()
