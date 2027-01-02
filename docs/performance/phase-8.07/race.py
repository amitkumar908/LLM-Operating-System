"""Hold a stale readiness response across a foreground completion, then verify recovery."""

import sys
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import private, save
from phase2 import desktop, new_chat
from phase705 import fixture
from playwright.sync_api import expect


def study(root):
    _, app, _ = fixture(root)
    with desktop(app) as p:
        new_chat(p, "Snapshot")
        entry = p.get_by_label("Message", exact=True)
        expect(entry).to_be_editable()
        monitor = p.get_by_title("Notification Center", exact=True)
        expect(monitor).to_have_attribute("aria-label", "Notification Center, 0 unread")
        held = []

        def hold(route):
            if not held:
                held.append((route, route.fetch()))
            else:
                route.continue_()

        p.route("**/health?workspace=true&notices_after=*", hold)
        with p.expect_request(lambda r: urlsplit(r.url).path == "/health"):
            p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        for _ in range(100):
            if held:
                break
            p.wait_for_timeout(10)
        assert held and held[0][1].json()["notices"]["items"] == []
        entry.fill("Offline survey")
        entry.press("Enter")
        expect(p.get_by_text("Notebook response.", exact=True).first).to_be_visible()
        expect(monitor).to_have_attribute("aria-label", "Notification Center, 0 unread")
        with p.expect_response(
            lambda r: (
                urlsplit(r.url).path == "/health"
                and bool(r.json().get("notices", {}).get("items"))
            ),
            timeout=4000,
        ):
            held[0][0].fulfill(response=held[0][1])
        expect(monitor).to_have_attribute("aria-label", "Notification Center, 1 unread")
        with p.expect_response(lambda r: urlsplit(r.url).path == "/health"):
            p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(monitor).to_have_attribute("aria-label", "Notification Center, 1 unread")
    return {"stale_snapshot_caught_up": True, "one_badge_after_replay": True}


if __name__ == "__main__":
    with private() as root:
        save(HERE / "race.json", study(root))
