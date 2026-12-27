"""Additional browser probes for Phase 7.01. Only synthetic files and loopback."""
import json
import runpy
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import BACK, FRONT, OUT, button, open_app, pair, snap, view


def inspect(root):
    from phase2 import StaticFiles, create_app, local_browser, serve
    from playwright.sync_api import sync_playwright

    folder = root / "demo" / "Field notes"
    folder.mkdir(parents=True)
    (folder / "Brief.txt").write_text("Harbor survey brief.", encoding="utf8")
    (folder / "Sample.bin").write_bytes(b"synthetic sample")
    app = create_app(workspace=folder.parent, history_directory=root / "history")
    app.mount("/", StaticFiles(directory=FRONT / "dist", html=True))
    data = {}
    with sync_playwright() as pw, local_browser(pw) as browser, serve(app) as origin, view(browser, origin, "interaction") as p:
        results = []
        p.on("response", lambda r: results.append([r.request.resource_type, r.status, r.url.split("?")[0].rsplit("/", 1)[-1]]))
        pair(p, app)
        launcher = button(p, "workspace")
        launcher.focus()
        launcher.press("Enter")
        p.keyboard.press("Escape")
        data["launcher_still_visible_after_escape"] = p.locator(".apps-panel").is_visible()
        if data["launcher_still_visible_after_escape"]:
            p.locator(".apps-panel-close").click()
        open_app(p, "Field notes")
        p.get_by_text("Brief.txt", exact=True).wait_for()
        data["file_row"] = p.locator(".dir-entry").first.evaluate("e=>[e.tagName,e.tabIndex,e.getAttribute('role')]")
        with p.expect_download() as download:
            p.get_by_text("Sample.bin", exact=True).click()
        data["synthetic_download_bytes"] = download.value.path().stat().st_size
        p.locator(".crumb-btn").first.click()
        p.locator(".dir-entry").filter(has_text="Field notes").click()
        p.get_by_text("Brief.txt", exact=True).wait_for()
        win = p.locator(".window")
        initial = win.bounding_box()
        def drag(selector, dx, dy):
            box = p.locator(selector).bounding_box()
            x, y = box["x"] + box["width"]/2, box["y"] + box["height"]/2
            p.mouse.move(x,y)
            p.mouse.down()
            p.mouse.move(x+dx,y+dy,steps=6)
            p.mouse.up()
        drag(".win-titlebar", 60, 30)
        drag(".win-resize-handle", 90, 40)
        data["drag_resize"] = [initial,win.bounding_box()]
        win.locator("button[title=Close]").click()
        button(p,"Actions").click()
        dialog=p.locator("dialog[open]")
        data["dialog_sizes"] = []
        for width,height in [(1920,1080),(1536,864),(1366,768),(1280,720),(1024,768),(768,1024),(390,844)]:
            p.set_viewport_size({"width":width,"height":height})
            data["dialog_sizes"].append([width,height,dialog.bounding_box()])
        p.set_viewport_size({"width":1536,"height":864})
        p.keyboard.press("Tab")
        data["dialog_focus_inside"] = dialog.evaluate("e=>e.contains(document.activeElement)")
        p.keyboard.press("Escape")
        data["dialog_closed_and_focus_returned"] = [not dialog.count(),button(p,"Actions").evaluate("e=>document.activeElement===e")]
        p.set_viewport_size({"width":390,"height":844})
        p.reload()
        pair(p,app)
        open_app(p,"Terminal")
        p.get_by_placeholder("Enter prompt (Shift+Enter for newline)").wait_for()
        data["fresh_mobile_bounds"] = win.bounding_box()
        snap(p,"28-cold-mobile-terminal")
        data["unsuccessful_responses"] = sorted({(kind,status,path) for kind,status,path in results if status>=400})
    # Check sidebar and primary actions on both sides of the compact breakpoint.
    from phase2 import Config, load_config, save_config
    cfg = Config()
    cfg.agents.defaults.workspace = str(folder.parent)
    cfg.agents.defaults.provider = "custom"
    cfg.agents.defaults.model = "offline-fixture"
    config_file = root / "display-settings.json"
    save_config(cfg, config_file)
    settings_app = create_app(configured=True, config_reader=lambda: load_config(config_file, strict=True),
                              config_writer=lambda v: save_config(v, config_file))
    settings_app.mount("/", StaticFiles(directory=FRONT / "dist", html=True))
    rehearsal = create_app(rehearsal=True)
    rehearsal.mount("/", StaticFiles(directory=FRONT / "dist", html=True))
    with sync_playwright() as pw, local_browser(pw) as browser:
        with serve(settings_app) as origin, view(browser, origin, "settings-layout") as p:
            pair(p,settings_app)
            p.locator(".ww-settings-btn").click()
            p.get_by_label("Max Tokens").wait_for()
            p.locator("button[title=Maximize]").click()
            data["maximized_settings"] = []
            for width,height in [(1920,1080),(1536,864),(1366,768),(1280,720),(1024,768),(768,1024),(390,844)]:
                p.set_viewport_size({"width":width,"height":height})
                metrics=p.evaluate("""() => {
                    const side=document.querySelector('.settings-nav').getBoundingClientRect();
                    const pane=document.querySelector('.settings-content');
                    const save=document.querySelector('.settings-btn--save').getBoundingClientRect();
                    return {sidebar_width:side.width, pane_width:pane.clientWidth, pane_scroll_width:pane.scrollWidth,
                            save_right:save.right,save_bottom:save.bottom};
                }""")
                data["maximized_settings"].append([width,height,metrics])
        with serve(rehearsal) as origin, view(browser,origin,"rename") as p:
            pair(p,rehearsal)
            button(p,"Actions").click()
            p.get_by_label("Workspace file").fill("Survey.txt")
            p.get_by_label("Proposed text").fill("Synthetic survey")
            button(p,"Preview").click()
            button(p,"Approve").click()
            p.get_by_role("status").filter(has_text="applied").wait_for()
            p.get_by_label("Operation").select_option("rename")
            p.get_by_label("Workspace file").fill("Survey.txt")
            p.get_by_label("New name").fill("Harbor.txt")
            button(p,"Preview").click()
            button(p,"Reject").wait_for()
            p.keyboard.press("Escape")
            assert (rehearsal.state.workspace/"Survey.txt").is_file()
            assert not (rehearsal.state.workspace/"Harbor.txt").exists()
            button(p,"Actions").click()
            p.get_by_label("Operation").select_option("rename")
            p.get_by_label("Workspace file").fill("Survey.txt")
            p.get_by_label("New name").fill("Harbor.txt")
            button(p,"Preview").click()
            button(p,"Approve").click()
            p.get_by_role("status").filter(has_text="applied").wait_for()
            assert (rehearsal.state.workspace/"Harbor.txt").read_text()=="Synthetic survey"
            assert not (rehearsal.state.workspace/"Survey.txt").exists()
            data["rehearsal_rename"] = "Escape preserved original; separate approved preview renamed synthetic file."
    (OUT/"interactions.json").write_text(json.dumps(data,indent=2),encoding="utf8")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="p701-layout-") as tmp:
        root=Path(tmp)
        runpy.run_path(str(BACK/"tests/smoke/verify_phase3.py"))["isolate"](root/"profile",True)
        inspect(root)
