"""Production Assistant workflows with an isolated SQLite store and deterministic provider."""
import asyncio
import json
from urllib.parse import urlsplit
from uuid import uuid4

from phase2 import create_app, desktop, new_chat
from playwright.sync_api import expect

from nanobot.providers.base import LLMProvider, LLMResponse, ToolCallRequest
from nanobot.providers.errors import Failure, InferenceError

CODE = "print('क्षेत्र')"
MARKDOWN = (
    "# Field report\n\nA paragraph with `inline` code.\n\n1. First\n2. Second\n\n"
    "- North\n- South\n\n> Quoted observation\n\n| Station | Value |\n| --- | --- |\n| West | 4 |\n\n"
    + "```python\n" + CODE + "\n```\n\n<details>literal HTML</details>"
)


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def watch(page):
    errors, submissions = [], []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("request", lambda req: submissions.append(req.post_data_json)
            if req.method == "POST" and urlsplit(req.url).path.endswith("/runs") else None)
    return errors, submissions


def fixture(tmp_path):
    prompts = []

    async def chat(messages, **_):
        prompt = messages[-1]["content"]
        prompts.append(prompt)
        if '"documents"' in prompt:
            docs = json.loads(prompt)["documents"]
            return LLMResponse(json.dumps({"quotes": [{"source": i, "quote": d["text"]} for i, d in enumerate(docs)]}))
        if messages[-1]["role"] == "tool":
            latest = next(m["content"] for m in reversed(messages) if m["role"] == "user")
            if "three points" in latest:
                return LLMResponse("1. Deadline Friday.\n2. Review pending.\n3. Signoff pending.")
            return LLMResponse("Deadline Friday. Pending tasks are review and signoff.")
        if "project_notes.txt" in prompt and _.get("tools"):
            return LLMResponse(None, [ToolCallRequest(uuid4().hex, "read_file", {"path": "project_notes.txt"})], "tool_calls")
        if "Hold for review" in prompt:
            await asyncio.Event().wait()
        if "Timeout example" in prompt:
            raise InferenceError(Failure.TIMEOUT)
        return LLMResponse(MARKDOWN if "Field report" in prompt else "Notebook response.", reasoning_content="Private fixture reasoning")

    class Provider(LLMProvider):
        def get_default_model(self):
            return "offline-fixture"

        async def chat(self, messages, **options):
            return await chat(messages, **options)

    docs = tmp_path / "docs"
    docs.mkdir()
    app = create_app(workspace=docs, history_directory=tmp_path / "history", local_provider=Provider())
    return docs, app, prompts


def test_transcript_actions_library_and_privacy(tmp_path):
    _, app, calls = fixture(tmp_path)
    with desktop(app) as p:
        errors, submissions = watch(p)
        p.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=p.url.rstrip("/"))
        new_chat(p, "Field log")
        entry = p.get_by_label("Message", exact=True)
        selector = p.get_by_label("Conversation", exact=True)
        cid = selector.input_value()
        entry.fill("Field report")
        entry.press("Shift+Enter")
        p.keyboard.insert_text("क्षेत्र सूची")
        expect(entry).to_have_value("Field report\nक्षेत्र सूची")
        entry.evaluate("""el=>el.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',isComposing:true,bubbles:true}))""")
        assert not submissions
        entry.press("Enter")
        expect(p.locator(".run-state")).to_contain_text("completed")
        body = p.locator(".term-msg--assistant .message-text")
        assert body.count(), (p.locator('.reading-column').inner_text(), calls)
        assert body.get_by_role("heading", name="Field report").count(), (body.inner_text(), calls)
        assert body.locator("ul li").count() == body.locator("ol li").count() == 2
        assert body.locator("blockquote").inner_text() == "Quoted observation"
        assert body.locator("table th").count() == 2
        assert body.locator("code").first.inner_text() == "inline"
        assert not body.locator("details").count()
        button(p, "Copy code").click()
        assert p.evaluate("navigator.clipboard.readText()") == CODE
        button(p, "Copy response").click()
        assert p.evaluate("navigator.clipboard.readText()").replace("\r\n", "\n") == MARKDOWN
        entry.focus()
        entry.press("Control+v")
        expect(entry).to_have_value(MARKDOWN)
        entry.fill("Unsent private draft")
        new_chat(p, "Second log")
        expect(entry).to_have_value("")
        selector.select_option(cid)
        expect(entry).to_have_value("Unsent private draft")
        assert "Unsent private draft" not in p.evaluate("JSON.stringify([localStorage,sessionStorage])")
        # Historical source text can contain links even when the agent suppresses unverified citations.
        other = next(r["id"] for r in app.state.history.conversations() if r["id"] != cid)
        rid = app.state.history.begin(other, "Display the archived note")
        wide = "| " + " | ".join("Column" + str(i) for i in range(40)) + " |"
        divider = "| " + " | ".join(["---"] * 40) + " |"
        archived = ("[Site](https://example.org/report) and [Unsupported](data:text/plain,report)\n\n"
                    + wide + "\n" + divider + "\n" + wide + "\n\n```\n" + "value " * 250 + "\n```")
        app.state.history.finish(rid, "completed", [{"role": "assistant", "content": archived}])
        selector.select_option(other)
        safe_link = p.locator(".term-msg--assistant a")
        expect(safe_link).to_have_count(1)
        assert safe_link.get_attribute("rel") == "noopener noreferrer"
        assert safe_link.get_attribute("href") == "https://example.org/report"
        p.set_viewport_size({"width": 390, "height": 844})
        assert p.locator(".message-code,.message-table").evaluate_all(
            "els=>els.length===2 && els.every(e=>e.scrollWidth>e.clientWidth) && document.documentElement.scrollWidth<=innerWidth")
        p.set_viewport_size({"width": 1280, "height": 720})
        selector.select_option(cid)
        manage = button(p, "Manage conversations")
        manage.click()
        dlg = p.get_by_role("dialog", name="Manage conversations")
        button(dlg, "Rename").click()
        dlg.get_by_label("New conversation title").fill("Renamed field log")
        button(dlg, "Save title").click()
        expect(p.get_by_role("heading", name="Renamed field log", exact=True)).to_be_visible()
        manage.click()
        dlg.get_by_label("Search chats by title").fill("SECOND")
        assert dlg.locator(".chat-results button").all_text_contents() == ["Second log"]
        button(dlg, "Second log").click()
        selector.select_option(cid)
        manage.click()
        with p.expect_download() as result:
            button(dlg, "Export conversation").click()
        archive = json.loads(result.value.path().read_text(encoding="utf8"))
        assert archive == {"title": "Renamed field log", "historical": True, "messages": [
            {"role": "user", "content": "Field report\nक्षेत्र सूची"}, {"role": "assistant", "content": MARKDOWN}]}
        button(dlg, "Delete").click()
        button(dlg, "Back").click()
        assert app.state.history.get(cid)
        button(dlg, "Delete").click()
        button(dlg, "Confirm deletion").click()
        expect(selector).to_have_value("")
        assert [r["title"] for r in app.state.history.conversations()] == ["Second log"]
        assert len(submissions) == len(calls) == 1 and not errors


def test_backward_scroll_and_run_recovery(tmp_path):
    _, app, calls = fixture(tmp_path)
    with desktop(app) as p:
        errors, submissions = watch(p)
        new_chat(p, "History")
        selector = p.get_by_label("Conversation", exact=True)
        cid = selector.input_value()
        store = app.state.history
        for i in range(35):
            rid = store.begin(cid, f"Observation {i}")
            store.finish(rid, "completed", [{"role": "assistant", "content": f"Entry {i} " + "details " * 40}])
        new_chat(p, "Other")
        other = selector.input_value()
        selector.select_option(cid)
        expect(p.get_by_text("Observation 34", exact=True)).to_be_visible()
        assert p.locator(".term-msg").count() == 40
        scroller = p.locator(".transcript")
        scroller.evaluate("el=>el.scrollTop=0")
        anchor = p.get_by_text("Observation 15", exact=True)
        original = anchor.bounding_box()["y"]
        button(p, "Load older messages").click()
        expect(p.get_by_text("Observation 0", exact=True)).to_be_attached()
        assert abs(anchor.bounding_box()["y"] - original) < 4
        assert p.locator(".term-msg").count() == 70
        button(p, "Jump to latest").click()
        entry = p.get_by_label("Message", exact=True)
        entry.fill("Hold for review")
        entry.evaluate("""el=>{el.form.requestSubmit();el.form.requestSubmit()}""")
        expect(p.locator(".run-state")).to_contain_text("running")
        selector.select_option(other)
        expect(entry).to_be_enabled()
        selector.select_option(cid)
        expect(p.locator(".run-state")).to_contain_text("running")
        button(p, "Minimize Assistant").click()
        button(p, "Restore Assistant").click()
        p.reload()
        app.state.sessions.issue_code()
        p.get_by_label("Pairing code").fill(app.state.sessions.code)
        button(p, "Open workspace").click()
        expect(p.locator(".run-state")).to_contain_text("running")
        button(p, "Cancel run").click()
        expect(p.locator(".run-state")).to_contain_text("cancelled")
        assert len(submissions) == len(calls) == 1 and not errors
        entry.fill("Timeout example")
        entry.press("Enter")
        expect(p.locator(".run-state")).to_contain_text("timed out")
        button(p, "Review failed request for retry").click()
        expect(entry).to_have_value("Timeout example")
        assert len(submissions) == 2


def test_index_scope_followup_conflict_and_revocation(tmp_path):
    docs, app, _ = fixture(tmp_path)
    for name, day in (("west.md", "Friday"), ("east.md", "Monday")):
        (docs/name).write_text(f"The Spruce audit deadline is {day}.", encoding="utf8")
    with desktop(app) as p:
        errors, submissions = watch(p)
        p.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=p.url.rstrip("/"))
        new_chat(p, "Bound sources")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        button(p, "Documents").click()
        expect(p.get_by_text("No indexed documents.", exact=False)).to_be_visible()

        def index(name):
            button(p, "Index a document").click()
            p.get_by_label("Document relative path").fill(name)
            button(p, "Index document").click()
            expect(button(p, "Remove selected document "+name)).to_be_visible()

        def send(prompt):
            entry = p.get_by_label("Message", exact=True)
            entry.fill(prompt)
            entry.press("Enter")
            expect(p.locator(".term-msg--user").last).to_have_text(prompt)
            expect(entry).to_be_enabled()
            expect(p.locator(".run-state")).to_contain_text("completed")

        button(p, "Index a document").click()
        p.get_by_label("Document relative path").fill("missing.md")
        button(p, "Index document").click()
        expect(p.get_by_role("alert")).to_contain_text("Indexing failed")
        p.keyboard.press("Escape")
        expect(button(p, "Send")).to_be_disabled()
        index("east.md")
        index("west.md")
        send("What is the Spruce audit deadline?")
        link = button(p, "west.md · Line 1")
        link.click()
        button(p, "Copy excerpt").click()
        assert p.evaluate("navigator.clipboard.readText()") == "The Spruce audit deadline is Friday."
        button(p, "Open document").click()
        expect(p.locator(".fileviewer-code")).to_have_text("The Spruce audit deadline is Friday.")
        button(p, "Assistant").click()
        send("What deadline does it mention?")
        expect(p.locator(".run-details .citation-link")).to_have_count(1)
        assert submissions[-1]["document"] == "west.md"
        assert p.get_by_label("Conversation", exact=True).input_value() == cid
        send("What is the Spruce audit deadline and who owns it?")
        expect(p.get_by_label("Answer assessment")).to_have_text("Partially supported")
        send("How many satellites orbit Jupiter?")
        expect(p.get_by_label("Answer assessment")).to_have_text("Insufficient evidence")
        button(p, "Remove selected document west.md").click()
        send("What is the Spruce audit deadline?")
        expect(p.get_by_label("Answer assessment")).to_have_text("Sources disagree")
        expect(p.locator(".run-details .citation-link")).to_have_count(2)
        p.locator(".run-details .citation-link").first.click()
        button(p, "Next").click()
        expect(p.get_by_text("2 of 2")).to_be_visible()
        button(p, "Close source").click()
        (docs/"west.md").write_text("The Spruce audit date is under review.", encoding="utf8")
        p.get_by_text("Execution details", exact=True).click()
        button(p, "Check current run").click()
        expect(p.get_by_text("The source changed or is unavailable.", exact=False)).to_be_visible()
        assert not p.locator(".run-details .citation-link").count()
        assert len(submissions) == 5 and not errors


def test_conversation_source_continuity_and_expiry(tmp_path):
    docs, app, calls = fixture(tmp_path)
    (docs/"project_notes.txt").write_text("Deadline Friday. Pending tasks are review and signoff.")
    with desktop(app) as p:
        errors, submissions = watch(p)
        new_chat(p, "Project record")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        entry = p.get_by_label("Message", exact=True)
        prompts = ["Read project_notes.txt.", "What deadline does it mention?", "Which tasks are pending?",
                   "Summarize those requirements in three points."]
        for i, prompt in enumerate(prompts, 1):
            entry.fill(prompt)
            entry.press("Enter")
            expect(p.locator(".term-msg--assistant")).to_have_count(i)
            assert "Friday" in p.locator(".term-msg--assistant").last.inner_text()
        expect(p.locator(".term-msg--assistant").last.locator("ol li")).to_have_count(3)
        store = app.state.history
        evidence = store.export(cid)["sources"]
        assert len({row["run"] for row in evidence if row["path"] == "project_notes.txt"}) == 4
        assert len(submissions) == 4
        new_chat(p, "Isolated record")
        entry.fill("What deadline does it mention?")
        entry.press("Enter")
        expect(p.locator(".term-msg--assistant")).to_contain_text("Which document")
        assert len(store.export(cid)["runs"]) == 4
        mid = store.remember(cid, "Retain the saffron detail", "fact")
        p.get_by_label("Conversation", exact=True).select_option(cid)
        entry.fill("Recall the saffron detail")
        entry.press("Enter")
        expect(p.locator(".term-msg--assistant").last).to_contain_text("Notebook response.")
        with store.tx(True) as db:
            db.execute("UPDATE memory SET expires=0 WHERE id=?", (mid,))
        p.get_by_text("Execution details", exact=True).click()
        button(p, "Check current run").click()
        expect(p.get_by_text("The saved answer is no longer available.")).to_be_visible()
        assert not p.get_by_text("Notebook response.", exact=True).count()
        assert calls and not errors


def test_temporary_disconnect_reconnect_and_one_shot_stop(tmp_path):
    _, app, calls = fixture(tmp_path)
    with desktop(app) as p:
        errors, submissions = watch(p)
        new_chat(p, "Reconnect")
        entry = p.get_by_label("Message", exact=True)
        entry.fill("Hold for review")
        entry.press("Enter")
        expect(p.locator(".run-state")).to_contain_text("running")
        p.context.set_offline(True)
        p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(p.get_by_text("Connection interrupted", exact=True)).to_be_visible()
        p.context.set_offline(False)
        p.evaluate("window.dispatchEvent(new Event('online'))")
        expect(p.get_by_text("Connected", exact=True)).to_be_visible()
        button(p, "Cancel run").click()
        expect(p.locator(".run-state")).to_contain_text("cancelled")
        assert len(calls) == len(submissions) == 1
        assert all("ERR_INTERNET_DISCONNECTED" in error for error in errors), errors
        p.get_by_label("Conversation", exact=True).select_option("temporary")
        entry.fill("Hold for review")
        entry.press("Enter")
        p.wait_for_function("document.querySelector('.terminal-send')?.textContent==='Stop'")
        button(p, "Cancel run").click()
        expect(p.locator(".term-msg--error")).to_contain_text("cancelled")
        assert len(calls) == 2 and len(app.state.history.conversations()) == 1


def test_second_paired_tab_rejoins_active_run_without_redispatch(tmp_path):
    _, app, calls = fixture(tmp_path)
    with desktop(app) as first:
        new_chat(first, "Shared notebook")
        cid = first.get_by_label("Conversation", exact=True).input_value()
        entry = first.get_by_label("Message", exact=True)
        entry.fill("Hold for review")
        entry.press("Enter")
        expect(first.locator(".run-state")).to_contain_text("running")
        rid = app.state.history.export(cid)["runs"][0]["id"]
        second = first.context.new_page()
        errors, submissions = watch(second)
        second.goto(first.url)
        app.state.sessions.issue_code()
        second.get_by_label("Pairing code").fill(app.state.sessions.code)
        button(second, "Open workspace").click()
        second.get_by_label("Conversation", exact=True).select_option(cid)
        expect(second.locator(".run-state")).to_contain_text("running")
        second.get_by_text("Execution details", exact=True).click()
        expect(second.locator(".execution code")).to_have_text(rid)
        button(second, "Cancel run").click()
        expect(second.locator(".run-state")).to_contain_text("cancelled")
        assert len(calls) == 1 and not submissions and not errors
        assert len(app.state.history.export(cid)["runs"]) == 1
        second.close()
