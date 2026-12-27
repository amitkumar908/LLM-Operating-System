"""Phase 7.13 production Chrome checks using synthetic local workspaces."""

import re
from pathlib import Path

from fastapi.staticfiles import StaticFiles
from phase2 import create_app, desktop, new_chat, serve
from phase705 import button, fixture
from phase709 import nav, preview
from phase710 import configured
from playwright.sync_api import expect, sync_playwright

ASSETS = Path(__file__).resolve().parents[3] / "os_frontend" / "dist"


def test_input_focus_and_multilingual_paste(tmp_path):
    _, app, prompts = fixture(tmp_path)
    with desktop(app) as p:
        new_chat(p, "हिंदी project · 📝")
        entry = p.get_by_label("Message", exact=True)
        entry.focus()
        p.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=p.url.rstrip("/"))
        limit = int(entry.get_attribute("maxlength"))
        text = "Check क्षेत्र report\nemoji 📝 &<>\n" + "x" * limit
        p.evaluate("text=>navigator.clipboard.writeText(text)", text)
        entry.press("Control+v")
        assert entry.evaluate(
            "e=>e.value.length===e.maxLength && e.value.includes('क्षेत्र') && e.value.includes('📝')"
        )
        entry.press("Control+Enter")
        assert not prompts
        entry.fill("क्षेत्र review")
        for width, height in [(390, 844), (390, 320), (844, 390), (390, 844)]:
            p.set_viewport_size({"width": width, "height": height})
            entry.scroll_into_view_if_needed()
            assert entry.evaluate(
                "e=>{const b=e.getBoundingClientRect();return b.top>=0 && b.bottom<=innerHeight}"
            )
            expect(entry).to_be_focused()
        nav(p, "Memory")
        add = button(p, "Add memory")
        add.press("Enter")
        body = p.get_by_label("Memory content")
        expect(body).to_be_focused()
        body.fill("Review नमस्ते")
        button(p, "Save memory").press("Enter")
        expect(add).to_be_focused()
        button(p, "Edit memory").press("Enter")
        expect(body).to_be_focused()
        body.press("End")
        body.press("!")
        button(p, "Save memory").press("Enter")
        expect(p.get_by_role("region", name="Memory details")).to_contain_text("Revision 2")
        button(p, "Forget memory").press("Enter")
        button(p, "Confirm forget memory").press("Enter")
        expect(add).to_be_focused()
        nav(p, "Desktop")
        quick = p.get_by_label("Quick chat", exact=True)
        quick.fill("अभी composing")
        for props in [{"isComposing": True}, {"keyCode": 229}, {"repeat": True}, {"ctrlKey": True}]:
            quick.evaluate(
                """(e,props)=>e.dispatchEvent(new KeyboardEvent('keydown',
                          {key:'Enter',bubbles:true,...props}))""",
                props,
            )
        expect(quick).to_have_value("अभी composing")
        assert not prompts
        quick.press("Enter")
        panel = p.locator(".ww-chat-panel")
        expect(panel).to_be_visible()
        placement = p.get_by_label("Move chat panel")
        placement.select_option("top-left")
        expect(panel).to_have_css("left", "0px")
        placement.select_option("bottom-right")
        p.set_viewport_size({"width": 320, "height": 235})
        assert panel.evaluate(
            "e=>{const b=e.getBoundingClientRect();return b.top>=0 && b.right<=innerWidth && b.bottom<=innerHeight+1}"
        )
        button(p, "Close panel").press("Enter")
        expect(button(p, "Quick chat responses")).to_be_focused()


def test_preview_focus_and_consequence():
    app = create_app(rehearsal=True)
    with desktop(app) as p:
        p.set_viewport_size({"width": 320, "height": 568})
        nav(p, "Approvals")
        trigger = button(p, "Actions")
        trigger.press("Enter")
        preview(p, "create", "sample.txt", "Synthetic सामग्री")
        dlg = p.get_by_role("dialog", name="Workspace actions")
        expect(dlg.get_by_role("heading", name="create · sample.txt")).to_be_focused()
        expect(dlg).to_have_accessible_description(re.compile("pending"))
        p.keyboard.press("Enter")
        assert not (app.state.workspace / "sample.txt").exists()
        audit_surface(p, "pending change")
        for key in ["Tab", "Tab", "Shift+Tab"]:
            p.keyboard.press(key)
            assert dlg.evaluate("e=>e.contains(document.activeElement)")
        p.keyboard.press("Escape")
        expect(trigger).to_be_focused()
        expect(p.get_by_text("1 pending approval", exact=True)).to_be_visible()


def test_pairing_error_association(tmp_path):
    _, app, _ = fixture(tmp_path)
    with desktop(app) as p:
        p.reload()
        field = p.get_by_label("Pairing code")
        field.fill("invalid-synthetic")
        field.press("Enter")
        expect(field).to_have_attribute("aria-invalid", "true")
        expect(field).to_have_accessible_description(
            "Pairing failed. Check the code in the server terminal."
        )
        audit_surface(p, "rejected pairing code")
        field.fill(app.state.sessions.code)
        assert not field.get_attribute("aria-invalid")
        field.press("Enter")
        expect(p.get_by_text("Connected", exact=True)).to_be_visible()


def test_native_zoom_text_size_and_contrast(tmp_path, capsys):
    _, app, _ = fixture(tmp_path)
    app.mount("/", StaticFiles(directory=ASSETS, html=True))
    with serve(app) as origin, sync_playwright() as pw:
        with pw.chromium.launch_persistent_context(
            tmp_path / "chrome",
            channel="chrome",
            no_viewport=True,
            args=[
                "--window-size=1280,820",
                "--disable-background-networking",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
            ],
        ) as context:
            p = context.pages[0]
            p.goto(origin)
            p.get_by_label("Pairing code").fill(app.state.sessions.code)
            button(p, "Open workspace").click()
            new_chat(p, "Zoom fixture")
            settings = context.new_page()
            settings.goto("chrome://settings/appearance")
            base = p.evaluate("devicePixelRatio")
            trigger = p.get_by_title("Notification Center")
            for factor in [1, 1.25, 1.5, 1.75, 2, 4, 1]:
                settings.evaluate(
                    "v=>new Promise(done=>chrome.settingsPrivate.setDefaultZoom(v,done))", factor
                )
                p.bring_to_front()
                p.wait_for_function("r=>Math.abs(devicePixelRatio-r)<.02", arg=base * factor)
                assert p.evaluate("document.documentElement.scrollWidth===innerWidth")
                trigger.press("Enter")
                dlg = p.get_by_role("dialog", name="Notification Center")
                expect(dlg).to_be_visible()
                assert dlg.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
                p.keyboard.press("Escape")
                expect(trigger).to_be_focused()
                if factor in (2, 4):
                    for app_name in (
                        "Files",
                        "Memory",
                        "Tasks",
                        "Approvals",
                        "Settings",
                        "Desktop",
                        "Assistant",
                    ):
                        nav(p, app_name)
                        expect(p.get_by_role("main", name=app_name, exact=True)).to_be_visible()
                        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
                with capsys.disabled():
                    print(
                        "Native zoom",
                        int(factor * 100),
                        p.evaluate("[innerWidth,innerHeight,devicePixelRatio]"),
                    )
            for theme in ["light", "dark"]:
                p.emulate_media(color_scheme=theme)
                trigger.press("Tab")
                p.keyboard.press("Shift+Tab")
                expect(trigger).to_be_focused()
                ratio = trigger.evaluate("""e=>{
                    const sample=(c)=>{
                        const ctx=document.createElement('canvas').getContext('2d');
                        ctx.fillStyle=c;ctx.fillRect(0,0,1,1);
                        const v=Array.from(ctx.getImageData(0,0,1,1).data).slice(0,3).map(n=>{
                            const x=n/255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4});
                        return v[0]*.2126+v[1]*.7152+v[2]*.0722};
                    if(!e.matches(':focus-visible')||getComputedStyle(e).outlineStyle==='none')return 0;
                    let bg=e.parentElement;while(getComputedStyle(bg).backgroundColor==='rgba(0, 0, 0, 0)')bg=bg.parentElement;
                    const a=sample(getComputedStyle(e).outlineColor),b=sample(getComputedStyle(bg).backgroundColor);
                    return (Math.max(a,b)+.05)/(Math.min(a,b)+.05)
                }""")
                with capsys.disabled():
                    print("Focus contrast", theme, round(ratio, 2))
                assert ratio >= 3
            p.emulate_media(forced_colors="active", reduced_motion="reduce")
            assert p.evaluate(
                "matchMedia('(forced-colors:active)').matches && matchMedia('(prefers-reduced-motion:reduce)').matches"
            )
            trigger.press("Enter")
            dlg = p.get_by_role("dialog", name="Notification Center")
            assert dlg.evaluate("e=>getComputedStyle(e).animationName==='none'")
            p.keyboard.press("Tab")
            assert dlg.evaluate(
                "e=>e.contains(document.activeElement) && getComputedStyle(document.activeElement).outlineStyle!=='none'"
            )
            p.keyboard.press("Escape")
            settings.evaluate("""()=>new Promise((done,reject)=>chrome.settingsPrivate.setPref(
                'webkit.webprefs.default_font_size',32,'',ok=>ok?done():reject('font preference unavailable')))""")
            p.wait_for_function(
                "parseFloat(getComputedStyle(document.documentElement).fontSize)>=32"
            )
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            entry = p.get_by_label("Message", exact=True)
            for width in [1366, 768, 390, 320]:
                p.set_viewport_size({"width": width, "height": 800})
                entry.focus()
                assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                    "200% text",
                    width,
                )
                assert entry.evaluate(
                    "e=>{const b=e.getBoundingClientRect();return b.right<=innerWidth && b.width>24}"
                )
            entry.fill("Text size test")
            expect(entry).to_have_value("Text size test")
            trigger.press("Enter")
            expect(button(p, "Close notifications")).to_be_visible()
            p.keyboard.press("Escape")
            expect(trigger).to_be_focused()


def audit_surface(page, label):
    if not page.evaluate("!!window.axe"):
        page.add_script_tag(path=str(ASSETS.parent / "node_modules/axe-core/axe.min.js"))
    violations = page.evaluate("""async ()=> (await axe.run(document, {runOnly: {type:'tag',
        values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}}))
        .violations.map(v=>[v.id,v.nodes.map(n=>n.target)])""")
    assert not violations, (label, violations)


def test_keyboard_source_preview_and_invalid_settings(tmp_path):
    docs, app, _ = fixture(tmp_path)
    (docs / "west.md").write_text("The Spruce audit deadline is Friday.", encoding="utf8")
    with desktop(app) as p:
        p.set_viewport_size({"width": 320, "height": 568})
        new_chat(p, "Source review")
        button(p, "Index a document").press("Enter")
        p.get_by_label("Document relative path").fill("west.md")
        button(p, "Index document").press("Enter")
        expect(button(p, "Remove selected document west.md")).to_be_visible()
        entry = p.get_by_label("Message", exact=True)
        entry.fill("What is the Spruce audit deadline?")
        entry.press("Enter")
        expect(p.locator(".run-state")).to_contain_text("completed")
        expect(entry).to_be_focused()
        link = button(p, "west.md · Line 1")
        link.press("Enter")
        source = p.get_by_role("dialog", name="Source evidence")
        expect(source).to_have_accessible_description("west.md Line 1")
        for theme in ("light", "dark"):
            p.emulate_media(color_scheme=theme)
            audit_surface(p, theme + " evidence")
        p.keyboard.press("Escape")
        expect(link).to_be_focused()
        link.press("Enter")
        button(p, "Open document").press("Enter")
        expect(p.locator(".fileviewer-code")).to_have_text("The Spruce audit deadline is Friday.")
        audit_surface(p, "cited preview")
    config_dir = tmp_path / "configured"
    config_dir.mkdir()
    configured_app, _, _ = configured(config_dir)
    with desktop(configured_app) as p:
        nav(p, "Settings")
        temp = p.get_by_label("Temperature", exact=True)
        temp.fill("4")
        expect(temp).to_have_attribute("aria-invalid", "true")
        expect(temp).to_have_accessible_description(re.compile(r"Range 0–2"))
        expect(button(p, "Save")).to_be_disabled()
        audit_surface(p, "invalid settings")


def test_minimize_restore_and_modal_keyboard_order(tmp_path):
    _, app, _ = fixture(tmp_path)
    with desktop(app) as p:
        nav(p, "Desktop")
        button(p, "Open Settings window").press("Enter")
        win = p.get_by_role("region", name="Settings", exact=True)
        button(win, "Minimize").press("Enter")
        expect(button(p, "Open launcher")).to_be_focused()
        button(p, "Settings (minimized)").press("Enter")
        expect(button(win, "Minimize")).to_be_focused()
        p.set_viewport_size({"width": 320, "height": 568})
        trigger = button(p, "Open navigation")
        trigger.press("Space")
        dlg = p.get_by_role("dialog", name="Workspace navigation")
        first = button(dlg, "Close navigation")
        expect(first).to_be_focused()
        p.keyboard.press("Tab")
        expect(button(dlg, "New chat")).to_be_focused()
        p.keyboard.press("Shift+Tab")
        expect(first).to_be_focused()
        p.keyboard.press("Escape")
        expect(trigger).to_be_focused()
