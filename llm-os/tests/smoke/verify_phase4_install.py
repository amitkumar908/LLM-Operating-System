"""Check the wheel or optional MCP extra using an offline uv environment and locked core dependencies."""

import argparse
import os
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
CHECKPOINT_SMOKE = BACKEND / "tests/smoke/verify_phase3.py"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["wheel", "mcp"])
    mode = parser.parse_args().mode
    with tempfile.TemporaryDirectory(prefix="p4-install-") as temp:
        scratch = Path(temp)
        env = scratch / "env"
        python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

        def run(args, cwd=scratch):
            subprocess.run(args, cwd=cwd, check=True)

        run(["uv", "venv", "--no-project", "--offline", "--python", sys.executable, str(env)])
        if mode == "mcp":
            run(["uv", "pip", "install", "--offline", "--python", str(python), "mcp>=1.26,<2"])
        else:
            run([sys.executable, "-I", "-m", "hatchling", "build", "-t", "wheel", "-d", str(scratch)], BACKEND)
            wheel, = scratch.glob("*.whl")
            run(["uv", "pip", "install", "--python", str(python), "--offline", "--no-deps", str(wheel)])
        sites = subprocess.check_output([str(python), "-I", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
                                        cwd=scratch, text=True).strip()
        (Path(sites) / "locked-core.pth").write_text(sysconfig.get_path("purelib") + "\n", encoding="utf8")
        if mode == "mcp":
            run([str(python), "-I", "-X", "utf8", str(CHECKPOINT_SMOKE), "mcp"])
        else:
            run([str(python), "-I", "-X", "utf8", "-c", WHEEL_SMOKE, str(CHECKPOINT_SMOKE), str(env), str(scratch)])


WHEEL_SMOKE = """
import asyncio, runpy, sys
from pathlib import Path
guard, environment, root = map(Path, sys.argv[1:])
runpy.run_path(str(guard))["isolate"](root / "profile", False)
import httpx, nanobot
from nanobot.server import create_app
assert Path(nanobot.__file__).resolve().is_relative_to(environment)
async def smoke():
    workspace = root / "synthetic"
    workspace.mkdir()
    (workspace / "note.txt").write_text("wheel fixture", encoding="utf8")
    app = create_app(workspace=workspace)
    origin = "http://127.0.0.1:8000"
    async with app.router.lifespan_context(app), httpx.AsyncClient(base_url=origin, headers={"Origin": origin},
        transport=httpx.ASGITransport(app)) as client:
        assert (await client.get("/workspace/files")).status_code in (401, 403)
        pair = await client.post("/session", json={"code": app.state.sessions.code})
        pair.raise_for_status()
        client.headers["Authorization"] = "Bearer " + pair.json()["token"]
        assert (await client.get("/health")).json()["profile"] == "local-read-only"
        read = await client.get("/workspace/files/read", params={"path": "note.txt"})
        assert read.is_success and "wheel fixture" in read.text
        conversation = await client.post("/library/conversations",json={"title":"Wheel fixture"})
        conversation.raise_for_status()
        assert (await client.get("/library/conversations/"+conversation.json()["id"])).json()["title"]=="Wheel fixture"
        assert (await client.post("/library/documents/index",json={"paths":["note.txt"]})).is_success
        hits=(await client.post("/library/documents/search",json={"query":"fixture"})).json()
        assert hits[0]["excerpt"]=="wheel fixture"
asyncio.run(smoke())
print("Installed wheel startup, local pairing and synthetic read passed")
"""


if __name__ == "__main__":
    main()
