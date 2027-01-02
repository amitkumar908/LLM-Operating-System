"""Observe a native background tab and suspended renderer in a disposable Chrome profile."""

import asyncio
import os
import subprocess
import sys
import time
from pathlib import Path

import aiohttp
import httpx

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import ROOT, private, save
from phase2 import StaticFiles, serve
from phase705 import fixture
from phase712 import center, repair
from playwright.sync_api import expect, sync_playwright


async def command(endpoint, method, **params):
    async with (
        aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as client,
        client.ws_connect(endpoint) as channel,
        asyncio.timeout(5),
    ):
        await channel.send_json({"id": 1, "method": method, "params": params})
        while True:
            response = await channel.receive_json()
            if response.get("id") == 1:
                assert "error" not in response, response.get("error")
                return response["result"]


def observe(origin, app, profile, health):
    port_file = profile / "DevToolsActivePort"
    for _ in range(100):
        if port_file.exists():
            break
        time.sleep(0.1)
    debugging = "http://127.0.0.1:" + port_file.read_text().splitlines()[0]
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(debugging)
        page = browser.contexts[0].pages[0]
        page.goto(origin)
        repair(page, app)
        expect(page.get_by_title("Notification Center", exact=True)).to_have_attribute(
            "aria-label", "Notification Center, 0 unread"
        )
        # Disconnect the automation driver so its per-page focus emulation is removed.
        browser.close()
    with httpx.Client(base_url=debugging, trust_env=False) as control:
        tab = next(
            t for t in control.get("/json/list").json() if t["url"].startswith(origin)
        )
        endpoint = tab["webSocketDebuggerUrl"]

        def state():
            return asyncio.run(
                command(
                    endpoint, "Runtime.evaluate", expression="document.visibilityState"
                )
            )["result"]["value"]

        def activate(target):
            control.get("/json/activate/" + target["id"]).raise_for_status()

        assert state() == "visible"
        start = len(health)
        time.sleep(16)
        visible = len(health) - start
        assert 0 < visible <= 2
        other = control.put("/json/new?about:blank").json()
        activate(other)
        assert state() == "hidden"
        start = len(health)
        store = app.state.history
        cid = store.create("Unattended")
        for outcome in ("completed", "failed", "cancelled"):
            rid = store.begin(cid, "Offline observation")
            store.finish(rid, outcome)
        time.sleep(16)
        hidden = len(health) - start
        assert hidden == 0
        asyncio.run(command(endpoint, "Page.setWebLifecycleState", state="frozen"))
        start = len(health)
        time.sleep(16)
        frozen = len(health) - start
        assert frozen == 0
        asyncio.run(command(endpoint, "Page.setWebLifecycleState", state="active"))
        activate(tab)
        assert state() == "visible"
        with sync_playwright() as pw:
            browser = pw.chromium.connect_over_cdp(debugging)
            page = next(
                p for p in browser.contexts[0].pages if p.url.startswith(origin)
            )
            expect(
                page.get_by_title("Notification Center", exact=True)
            ).to_have_attribute("aria-label", "Notification Center, 3 unread")
            dialog = center(page)
            for label in ("Task completed", "Task failed", "Task cancelled"):
                expect(dialog.locator("li").filter(has_text=label)).to_have_count(1)
            browser.close()
        asyncio.run(
            command(
                control.get("/json/version").json()["webSocketDebuggerUrl"],
                "Browser.close",
            )
        )
    return {
        "background_tab_reported_state": "hidden",
        "restored_tab_reported_state": "visible",
        "lifecycle_frozen_via_cdp": True,
        "visible_idle_reads_16s": visible,
        "native_hidden_reads_16s": hidden,
        "hidden_frozen_reads_16s": frozen,
        "distinct_terminal_notices_after_restore": 3,
    }


def check(root):
    _, app, _ = fixture(root)
    health = []

    @app.middleware("http")
    async def count_health(request, call_next):
        if request.url.path == "/health":
            health.append(1)
        return await call_next(request)

    app.mount("/", StaticFiles(directory=ROOT / "os_frontend/dist", html=True))
    chrome = Path(os.environ["ProgramFiles"]) / "Google/Chrome/Application/chrome.exe"
    profile = root / "chrome"
    with serve(app) as origin:
        proc = subprocess.Popen(
            [
                chrome,
                "--headless=new",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-background-networking",
                "--remote-debugging-port=0",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
                "--user-data-dir=" + str(profile),
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            result = observe(origin, app, profile, health)
            proc.wait(timeout=8)
            return result
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=8)


if __name__ == "__main__":
    with private() as root:
        save(HERE / "visibility.json", check(root))
