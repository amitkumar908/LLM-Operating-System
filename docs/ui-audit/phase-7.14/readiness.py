"""A malformed successful response must not regain readiness or disable later recovery."""

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-os"))
sys.path.insert(0, str(ROOT / "llm-os/tests/smoke"))
from verify_phase3 import isolate

with tempfile.TemporaryDirectory(prefix="p714-health-") as tmp:
    root = Path(tmp)
    isolate(root / "profile", True)
    from phase2 import desktop
    from phase705 import button, fixture
    from phase712 import refresh
    from playwright.sync_api import expect

    _, app, _ = fixture(root)
    with desktop(app) as p:
        expect(p.get_by_text("Connected", exact=True)).to_be_visible()
        p.route("**/health?*", lambda r: r.fulfill(status=200, json={}))
        refresh(p)
        expect(p.get_by_text("Connection interrupted", exact=True)).to_be_visible()
        button(p, "Getting started").click()
        expect(p.get_by_role("dialog")).to_contain_text("Backend disconnected")
        p.keyboard.press("Escape")
        p.unroute("**/health?*")
        refresh(p)
        expect(p.get_by_text("Connected", exact=True)).to_be_visible()

        def malformed_feed(route):
            reply = route.fetch()
            data = reply.json()
            data["notices"] = {"items": [], "external": [], "cursor": "invalid"}
            route.fulfill(status=200, json=data)
            reply.dispose()

        p.route("**/health?*", malformed_feed)
        refresh(p)
        expect(p.get_by_text("Connection interrupted", exact=True)).to_be_visible()
        p.unroute("**/health?*")
        refresh(p)
        expect(p.get_by_text("Connected", exact=True)).to_be_visible()
print("Malformed readiness rejected; real read restored the paired workspace.")
