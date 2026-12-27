"""P07.03 preflight. Run against the P07.02 dist before rebuilding."""
import runpy
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from capture import BACK, FRONT, button, open_app, pair

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="p703-before-") as tmp:
        root = Path(tmp)
        runpy.run_path(str(BACK/"tests/smoke/verify_phase3.py"))["isolate"](root/"profile",True)
        from phase2 import StaticFiles, create_app, local_browser, serve
        from playwright.sync_api import sync_playwright
        workspace = root/"Harbor survey"
        workspace.mkdir()
        app = create_app(workspace=workspace, history_directory=root/"history")
        app.mount("/",StaticFiles(directory=FRONT/"dist",html=True))
        with sync_playwright() as pw, local_browser(pw) as browser, serve(app) as origin:
            page = browser.new_page(viewport={"width":1536,"height":864})
            page.goto(origin)
            pair(page,app)
            page.screenshot(path=HERE/"baseline-desktop.png")
            open_app(page,"Terminal")
            button(page,"New saved conversation").wait_for()
            page.screenshot(path=HERE/"baseline-terminal.png")
