"""Qualified desktop approval flows against the production UI and a leased synthetic workspace."""

from phase2 import create_app, desktop, new_chat
from phase705 import button
from playwright.sync_api import expect


def nav(p, name):
    if p.evaluate("matchMedia('(max-width:47.99rem)').matches"):
        button(p, "Open navigation").click()
    button(p, name).click()


def preview(p, op, target, content=None, destination=None):
    p.get_by_label("Operation", exact=True).select_option(op)
    p.get_by_label("Workspace file").fill(target)
    if content is not None:
        p.get_by_label("Proposed text").fill(content)
    if destination:
        p.get_by_label("New name").fill(destination)
    button(p, "Preview").click()
    expect(button(p, "Approve")).to_be_visible()


def test_linked_edit_close_monitor_lost_ack_and_explorer():
    app = create_app(rehearsal=True)
    with desktop(app) as p:
        root = app.state.workspace
        file = root / "draft.txt"
        file.write_bytes(b"one\nold line\nend")
        new_chat(p, "Draft review")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        store = app.state.history
        previous = store.begin(cid, "Review the synthetic draft")
        store.finish(previous, "completed", usage={"prompt_tokens": 12, "completion_tokens": 3})
        nav(p, "Tasks")
        button(p, "Browse workspace history").click()
        p.get_by_label("Search history").fill("Draft review")
        p.locator(".task-list button").first.click()
        p.get_by_text("Execution details", exact=True).click()
        expect(p.locator(".execution")).to_contain_text("prompt tokens 12")
        button(p, "Open conversation").click()
        execution = p.locator("details.execution")
        if execution.get_attribute("open") is None:
            p.get_by_text("Execution details", exact=True).click()
        button(p, "Request rehearsal action").click()
        button(p, "Actions").click()
        preview(p, "edit", file.name, "one\nnew line\nend")
        p.get_by_text("Inspect change").click()
        expect(p.get_by_label("Removed lines")).to_have_text("− old line")
        expect(p.get_by_label("Added lines")).to_have_text("+ new line")
        p.keyboard.press("Escape")
        expect(button(p, "Approve")).to_have_count(0)
        expect(p.get_by_text("1 pending approval", exact=True)).to_be_visible()
        assert file.read_bytes() == b"one\nold line\nend"
        button(p, "Refresh history").click()
        p.get_by_role("region", name="Approval history").locator(".task-list button").first.click()
        expect(p.get_by_role("region", name="Approval details")).to_contain_text("Draft review")
        button(p, "Open related task").click()
        expect(p.locator(".run-state")).to_contain_text("awaiting approval")
        button(p, "Open approval").click()
        button(p, "Review pending change").click()
        decisions = []

        def lose(route):
            resp = route.fetch()
            assert resp.ok
            resp.dispose()
            decisions.append(route.request.url)
            route.abort()

        p.route("**/actions/*/approve", lose)
        button(p, "Approve").click()
        expect(p.get_by_role("dialog")).to_contain_text("Recorded execution: completed")
        assert len(decisions) == 1 and file.read_bytes() == b"one\nnew line\nend"
        button(p, "Close").click()
        details = p.get_by_role("region", name="Approval details")
        expect(details).to_contain_text("approved")
        expect(details).to_contain_text("completed")
        button(p, "Open related task").click()
        expect(p.locator(".run-state")).to_contain_text("completed")
        button(p, "Open approval").click()
        button(p, "Open related conversation").click()
        expect(p.get_by_label("Conversation", exact=True)).to_have_value(cid)
        if p.locator("details.execution").get_attribute("open") is None:
            p.get_by_text("Execution details", exact=True).click()
        expect(p.get_by_text("Latest linked approval", exact=False)).to_contain_text(
            "approved · completed"
        )
        nav(p, "Files")
        expect(p.locator(".dir-name").filter(has_text=file.name)).to_be_visible()


def test_history_filters_pagination_launcher_and_small_screen():
    app = create_app(rehearsal=True)
    with desktop(app) as p:
        button(p, "Application launcher").click()
        launcher = p.get_by_role("dialog", name="Application launcher")
        launcher.locator("input").fill("Approvals")
        p.keyboard.press("Enter")
        expect(p.get_by_text("No matching records.")).to_be_visible()
        p.get_by_text("Permission overview", exact=True).click()
        expect(p.get_by_text("Execute shell commands", exact=True)).to_be_visible()
        with app.state.history.tx() as db:
            assert db.execute("SELECT count(*) FROM approval_record").fetchone()[0] == 0
        headers = {
            "Authorization": "Bearer " + app.state.sessions.token,
            "Origin": p.url.rstrip("/"),
        }
        for n in range(21):
            target = f"sample-{n:02d}.txt"
            response = p.request.post(
                p.url + "actions",
                data={"operation": "create", "target": target, "content": "sample"},
                headers=headers,
            )
            assert response.ok
            record = response.json()
            assert p.request.post(
                p.url + "actions/" + record["run"] + "/reject",
                data={"approval": record["approval"]},
                headers=headers,
            ).ok
        button(p, "Refresh history").click()
        history = p.get_by_role("region", name="Approval history")
        expect(history.locator(".task-list li")).to_have_count(20)
        button(p, "Next history page").click()
        expect(history.locator(".task-list li")).to_have_count(1)
        button(p, "Previous history page").click()
        p.get_by_label("Search history").fill("sample-09")
        p.get_by_label("Approval decision").select_option("rejected")
        p.get_by_label("Change type", exact=True).select_option("create")
        expect(history.locator(".task-list li")).to_have_count(1)
        history.locator(".task-list button").focus()
        p.keyboard.press("Enter")
        expect(p.get_by_role("region", name="Approval details")).to_contain_text("sample-09")
        p.get_by_label("Through date").fill("2000-01-01")
        expect(p.get_by_text("No matching records.")).to_be_visible()
        p.set_viewport_size({"width": 360, "height": 800})
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        button(p, "Actions").click()
        preview(p, "create", "mobile.txt", "narrow screen review")
        dialog = p.get_by_role("dialog")
        assert dialog.evaluate("e=>e.getBoundingClientRect().right<=innerWidth")
        button(p, "Reject").click()
        expect(dialog).to_contain_text("Request rejected")
        button(p, "Close").click()
        details = p.get_by_role("region", name="Approval details")
        expect(details).to_contain_text("mobile.txt")
        expect(details).to_contain_text("rejected")
        p.wait_for_load_state("networkidle")
        assert not list(app.state.workspace.iterdir())


def test_stale_target_fresh_preview_cancellation_and_repair():
    app = create_app(rehearsal=True)
    with desktop(app) as p:
        file = app.state.workspace / "sample.txt"
        file.write_bytes(b"v1")
        nav(p, "Approvals")
        button(p, "Actions").click()
        preview(p, "edit", file.name, "v2")
        file.write_bytes(b"new base")
        button(p, "Approve").click()
        expect(p.get_by_role("dialog")).to_contain_text("target, operation or approval changed")
        assert file.read_bytes() == b"new base"
        preview(p, "edit", file.name, "v3")
        expect(p.get_by_role("dialog").get_by_text("new base", exact=True)).to_be_visible()
        button(p, "Close").click()
        button(p, "Open related task").click()
        button(p, "Cancel run").click()
        expect(p.locator(".run-state")).to_contain_text("cancelled")
        button(p, "Open approval").click()
        expect(p.get_by_role("region", name="Approval details")).to_contain_text("cancelled")
        assert not app.state.approvals and file.read_bytes() == b"new base"
        button(p, "Actions").click()
        preview(p, "rename", file.name, destination="renamed.txt")
        p.reload()
        p.get_by_label("Pairing code").fill(app.state.sessions.code)
        button(p, "Open workspace").click()
        nav(p, "Approvals")
        expect(p.get_by_text("0 pending approvals", exact=True)).to_be_visible()
        assert file.exists() and not file.with_name("renamed.txt").exists()


def test_connector_and_cloud_each_require_their_own_decision(tmp_path):
    import httpx

    from nanobot.config.schema import Config
    from nanobot.providers.base import LLMProvider, LLMResponse

    class Provider(LLMProvider):
        def get_default_model(self):
            return "fixture"

        async def chat(self, messages, **kwargs):
            return LLMResponse(content="fixture")

    cfg = Config()
    cfg.agents.defaults.workspace = str(tmp_path)
    cfg.providers.openai.api_key = "synthetic-only-not-a-provider-key"
    (tmp_path / "sample.txt").write_text("Synthetic sharing sample", encoding="utf8")
    sent, activations = [], []

    def transport(request):
        sent.append(request)
        raise httpx.ReadError("synthetic uncertain delivery")

    async def connector(config, registry, resources):
        activations.append("local-status")
        return {"local_status": "connected"}

    app = create_app(
        configured=True,
        config_reader=lambda: cfg,
        provider_factory=lambda _: Provider(),
        cloud_transport=httpx.MockTransport(transport),
        connector=connector,
    )
    with desktop(app) as p:
        nav(p, "Approvals")
        button(p, "Actions").click()
        for target in ["local-status", "cloud"]:
            p.get_by_label("Operation", exact=True).select_option("enable")
            p.get_by_label("Integration").select_option(target)
            button(p, "Preview").click()
            expect(button(p, "Approve")).to_be_visible()
            assert not sent
            button(p, "Approve").click()
            expect(p.get_by_role("dialog")).to_contain_text("applied")
        assert activations == ["local-status"]
        p.get_by_label("Operation", exact=True).select_option("send")
        p.get_by_label("Workspace file").fill("sample.txt")
        button(p, "Preview").click()
        dlg = p.get_by_role("dialog")
        expect(dlg).to_contain_text("gpt-4o-mini")
        expect(dlg).to_contain_text("api.openai.com")
        expect(dlg).to_contain_text("Synthetic sharing sample")
        assert cfg.providers.openai.api_key not in dlg.inner_text() and not sent
        button(p, "Approve").click()
        expect(dlg).to_contain_text("uncertain", ignore_case=True)
        button(p, "Close").click()
        p.get_by_text("Connector and cloud decision log", exact=True).click()
        expect(p.get_by_text("cloud document · approve · uncertain", exact=False)).to_be_visible()
        assert len(sent) == 1 and cfg.providers.openai.api_key not in p.locator("body").inner_text()
