"""Check Chrome's native page zoom using a new disposable browser profile."""
import base64
import json
import runpy
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from verify import BACK, FRONT, pair


def check(root):
    from phase2 import StaticFiles, create_app, serve
    from playwright.sync_api import sync_playwright

    workspace = root / "Zoom sample"
    workspace.mkdir()
    app = create_app(workspace=workspace, history_directory=root / "history")
    app.mount("/", StaticFiles(directory=FRONT / "dist", html=True))
    with serve(app) as origin, sync_playwright() as pw:
        profile = pw.chromium.launch_persistent_context(
            user_data_dir=root / "chrome", channel="chrome", no_viewport=True,
            args=["--window-size=1366,768", "--disable-background-networking",
                  "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1"],
        )
        try:
            p = profile.pages[0]
            p.goto(origin)
            pair(p, app)
            from phase2 import new_chat
            new_chat(p,"Zoom review")
            composer = p.get_by_label("Message", exact=True)
            composer.wait_for()
            before = p.evaluate("({width:innerWidth, dpr:devicePixelRatio})")
            settings = profile.new_page()
            settings.goto("chrome://settings/appearance")
            settings.evaluate("new Promise(resolve => chrome.settingsPrivate.setDefaultZoom(2, resolve))")
            p.bring_to_front()
            p.wait_for_function("devicePixelRatio >= " + str(before["dpr"] * 1.99))
            after = p.evaluate("""() => ({
                width: innerWidth, height: innerHeight, dpr: devicePixelRatio,
                pageWidth: document.documentElement.scrollWidth,
                composerBottom: document.querySelector('.saved-composer textarea').getBoundingClientRect().bottom
            })""")
            assert after["pageWidth"] <= after["width"] + 1
            assert after["composerBottom"] <= after["height"] + 1, after
            composer.click()
            composer.fill("Draft at double zoom")
            assert composer.input_value() == "Draft at double zoom"
            pixels=profile.new_cdp_session(p).send("Page.captureScreenshot", {"format":"png", "captureBeyondViewport":False})
            (HERE/"19-native-zoom.png").write_bytes(base64.b64decode(pixels["data"]))
            p.get_by_role("button", name="Open navigation").click()
            p.get_by_role("dialog", name="Workspace navigation").get_by_role("button", name="Files", exact=True).click()
            p.get_by_role("heading", name="Workspace files").wait_for()
            (HERE / "native-zoom.json").write_text(
                json.dumps({"before": before, "at_200_percent": after}, indent=2) + "\n", encoding="utf-8"
            )
        finally:
            profile.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="p703-zoom-") as folder:
        root = Path(folder)
        runpy.run_path(str(BACK / "tests/smoke/verify_phase3.py"))["isolate"](root / "profile", True)
        check(root)
