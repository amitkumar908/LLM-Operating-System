"""Exercise the real --configured entry, pairing form and Files in production Chrome."""

import json
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SMOKE = ROOT / "llm-os/tests/smoke"


def host(source, work):
    sys.path[:0] = [str(source), str(SMOKE)]
    from verify_phase3 import isolate

    isolate(work / "profile", False)
    docs = work / "Documents"
    docs.mkdir()
    (docs / "survey.txt").write_text("Field survey", encoding="utf8")
    cfg = work / "fixture-settings.json"
    cfg.write_text(
        json.dumps({"agents": {"defaults": {"workspace": str(docs)}}}), encoding="utf8"
    )
    history = work / "fixture-history"
    history.mkdir()
    import uvicorn
    from fastapi.staticfiles import StaticFiles
    from nanobot import server
    from nanobot.config.loader import load_config, save_config

    assert Path(server.__file__).resolve().is_relative_to(source)

    def serve(app, **options):
        app.mount("/", StaticFiles(directory=ROOT / "os_frontend/dist", html=True))
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            host, port = listener.getsockname()
            options.update(host=host, port=port, log_level="warning")
            instance = uvicorn.Server(uvicorn.Config(app, **options))
            task = threading.Thread(target=instance.run, kwargs={"sockets": [listener]})
            task.start()
            try:
                deadline = time.monotonic() + 20
                while not instance.started:
                    if not task.is_alive() or time.monotonic() >= deadline:
                        raise RuntimeError("CLI lifespan did not start")
                    time.sleep(0.001)
                print(
                    json.dumps([f"http://{host}:{port}", app.state.sessions.code]),
                    flush=True,
                )
                for command in sys.stdin:
                    if command.strip() == "stop":
                        break
                    assert command.strip() == "code"
                    print(json.dumps(app.state.sessions.code), flush=True)
            finally:
                instance.should_exit = True
                task.join(35)
                assert not task.is_alive() and app.state.history.lease is None

    create_app = server.create_app

    def fixture_app(**options):
        return create_app(
            **options,
            config_reader=lambda: load_config(cfg, strict=True),
            config_writer=lambda data: save_config(data, cfg),
            history_directory=history,
        )

    with (
        patch.object(server, "create_app", fixture_app),
        patch.object(uvicorn, "run", serve),
        patch.object(sys, "argv", ["nanobot.server", "--configured"]),
    ):
        server.main()


def visit(pw, source, work, trace):
    from phase2 import local_browser
    from startup_audit import MARKS, capture_trace

    start = time.perf_counter()
    cmd = [sys.executable, "-I", "-X", "utf8", __file__, str(source), str(work)]
    with subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as child:
        try:
            origin, code = json.loads(child.stdout.readline())
            ready = (time.perf_counter() - start) * 1000
            rows = []
            with (
                local_browser(pw) as browser,
                browser.new_context(service_workers="block") as ctx,
            ):
                ctx.route(
                    "**/*",
                    lambda route: (
                        route.continue_()
                        if urlsplit(route.request.url).netloc == urlsplit(origin).netloc
                        else route.abort()
                    ),
                )
                page = ctx.new_page()
                page.set_default_timeout(12000)
                page.add_init_script(MARKS)
                for state in ("fresh", "revisit"):
                    if state == "revisit":
                        child.stdin.write("code\n")
                        child.stdin.flush()
                        code = json.loads(child.stdout.readline())
                    page.bring_to_front()
                    page.goto(origin)
                    entry = page.get_by_label("Pairing code")
                    entry.fill(code)
                    stamp = time.perf_counter()
                    page.get_by_role(
                        "button", name="Open workspace", exact=True
                    ).click()
                    page.get_by_text("Connected", exact=True).first.wait_for()
                    connected = (time.perf_counter() - stamp) * 1000
                    page.get_by_role("button", name="Files", exact=True).click()
                    page.get_by_text("survey.txt", exact=True).first.wait_for()
                    files = (time.perf_counter() - start) * 1000
                    fcp = page.evaluate(
                        "performance.getEntriesByName('first-contentful-paint')[0].startTime"
                    )
                    rows.append(
                        {
                            "state": state,
                            "cli_ready_ms": ready,
                            "pair_ms": connected,
                            "fcp_ms": fcp,
                            "pair_through_file_ms": (time.perf_counter() - stamp)
                            * 1000,
                            "launch_through_file_ms": files,
                        }
                    )
                if trace is not None:
                    trace.extend(capture_trace(ctx.new_cdp_session(page), page, origin))
        finally:
            child.stdin.write("stop\n")
            child.stdin.flush()
            assert child.wait(timeout=40) == 0
    return rows


def main():
    sys.path[:0] = [str(HERE), str(HERE.with_name("phase-8.01"))]
    from bench import isolate
    from experiment import save, source_copy
    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory(prefix="p802-ui-") as tmp:
        root = Path(tmp)
        isolate(root / "profile", True)
        arms = {arm: source_copy(root, arm) for arm in ("baseline", "candidate")}
        rows = []
        with sync_playwright() as pw:
            for i in range(20):
                for arm in list(arms) if i % 2 == 0 else list(reversed(arms)):
                    trace = [] if i == 19 else None
                    for row in visit(pw, arms[arm], root / f"{i}-{arm}", trace):
                        rows.append(dict(arm=arm, pair=i, **row))
                    if trace is not None:
                        save(f"trace-{arm}.json", trace)
        save("desktop.json", rows)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        main()
    else:
        host(Path(sys.argv[1]), Path(sys.argv[2]))
