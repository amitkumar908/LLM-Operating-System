"""Build Phase 7 from Git and exercise both complete stacks with real paired browsers."""

import gzip
import io
import re
import shutil
import subprocess
import sys
import time
import zipfile
from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REV = "352747780fe7b05505c665f729536e5b795ddc22"


def server(repo, work):
    back = repo / "llm-os"
    sys.path[:0] = [str(back), str(back / "tests"), str(back / "tests/smoke")]
    from verify_phase3 import isolate

    isolate(work / "profile", True)
    from fastapi.responses import HTMLResponse
    from nanobot.session import retrieval
    from phase2 import StaticFiles, serve
    from phase705 import fixture

    assert Path(retrieval.__file__).is_relative_to(back)
    docs, app, _ = fixture(work)
    (docs / "plan.md").write_text(
        "The Atlas audit deadline is Friday.", encoding="utf8"
    )
    for i in range(50):
        (docs / f"{i:04}.txt").write_text("Survey fixture", encoding="utf8")

    @app.get("/control", response_class=HTMLResponse)
    def control():
        return "<!doctype html><title>Control</title><main>Plain control</main>"

    app.mount("/", StaticFiles(directory=repo / "os_frontend/dist", html=True))
    with serve(app) as origin:
        retrieval.refresh(app.state.history, ["plan.md"])
        print("READY " + origin, flush=True)
        for line in sys.stdin:
            if line.strip() == "pair":
                app.state.sessions.issue_code()
                print("PAIR " + app.state.sessions.code, flush=True)
            else:
                break


@contextmanager
def host(repo, work):
    work.mkdir()
    with subprocess.Popen(
        [sys.executable, "-I", "-X", "utf8", __file__, "server", repo, work],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as child:

        def read(tag):
            while line := child.stdout.readline():
                if line.startswith(tag + " "):
                    return line.strip().split(" ", 1)[1]
            raise RuntimeError("Synthetic server exited")

        try:
            origin = read("READY")

            def pair():
                child.stdin.write("pair\n")
                child.stdin.flush()
                return SimpleNamespace(
                    state=SimpleNamespace(sessions=SimpleNamespace(code=read("PAIR")))
                )

            yield origin, pair
        finally:
            child.stdin.close()
            child.wait(timeout=30)


def desktop():
    output = HERE / "final" if sys.argv[1:] == ["final"] else HERE
    output.mkdir(exist_ok=True)
    sys.path.insert(0, str(HERE.with_name("phase-8.03")))
    import citations
    import files
    from fixture import private, save
    from phase2 import local_browser
    from phase711 import launch
    from phase712 import repair
    from playwright.sync_api import sync_playwright

    with private() as tmp, ExitStack() as stack:
        old = tmp / "old"
        with zipfile.ZipFile(
            io.BytesIO(
                subprocess.check_output(
                    ["git", "archive", "--format=zip", REV], cwd=ROOT
                )
            )
        ) as archive:
            archive.extractall(old)
        shutil.copytree(
            ROOT / "os_frontend/node_modules", old / "os_frontend/node_modules"
        )
        subprocess.run(["npm.cmd", "run", "build"], cwd=old / "os_frontend", check=True)
        bundle = {}
        for key, repo in (("phase7", old), ("phase8", ROOT)):
            dist = repo / "os_frontend/dist"
            name = re.search(
                r'<script[^>]*src="([^"]+\.js)"', (dist / "index.html").read_text()
            )[1]
            entry = (dist / name.lstrip("/")).read_bytes()
            bundle[key] = {
                "entry": name,
                "entry_bytes": len(entry),
                "entry_gzip9": len(gzip.compress(entry, compresslevel=9)),
            }
        save(output / "entry-bundles.json", bundle)
        if sys.argv[1:] == ["bundle"]:
            return
        servers = {
            key: stack.enter_context(host(repo, tmp / key))
            for key, repo in (("phase7", old), ("phase8", ROOT))
        }
        pw = stack.enter_context(sync_playwright())
        browser = stack.enter_context(local_browser(pw))
        rows = []
        for i in range(20):
            for arm in list(servers)[:: 1 if i % 2 == 0 else -1]:
                origin, pair = servers[arm]
                data = files.run_page(pw, pair(), origin)
                cite = citations.sample(browser, pair(), origin, i)
                with local_browser(pw) as cold:
                    p = cold.new_page()
                    p.goto(origin + "/control")
                    p.wait_for_function(
                        "performance.getEntriesByName('first-contentful-paint').length"
                    )
                    control = p.evaluate(
                        "performance.getEntriesByName('first-contentful-paint')[0].startTime"
                    )
                with browser.new_context() as ctx:
                    p = ctx.new_page()
                    p.goto(origin)
                    repair(p, pair())
                    start = time.perf_counter()
                    dlg, field = launch(p, "Files")
                    opened = time.perf_counter()
                    dlg.locator(".launcher-result").first.wait_for()
                    found = time.perf_counter()
                    field.press("Enter")
                    selected = time.perf_counter()
                    p.get_by_role("region", name="Files", exact=True).get_by_title(
                        "0000.txt", exact=True
                    ).wait_for()
                    end = time.perf_counter()
                    palette = [
                        round(1000 * (b - a), 2)
                        for a, b in zip(
                            (start, opened, found, selected),
                            (opened, found, selected, end),
                        )
                    ]
                rows.append(
                    {
                        "pair": i,
                        "arm": arm,
                        "files": data,
                        "citation": cite,
                        "plain_fcp_ms": control,
                        "palette_stages_ms": palette,
                    }
                )
                save(output / "desktop.json", {"bundles": bundle, "rows": rows})
                print("finished", i, arm, flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["server"]:
        server(*map(Path, sys.argv[2:]))
    else:
        sys.path.insert(0, str(HERE.with_name("phase-8.04")))
        desktop()
