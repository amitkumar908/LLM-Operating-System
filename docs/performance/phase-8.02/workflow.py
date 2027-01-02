"""One fresh configured desktop on a private loopback port, using offline construction."""

import sys
import time

print("started", flush=True)
import asyncio
import json
import socket
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACK = HERE.parents[2] / "llm-os"
source, work = map(Path, sys.argv[1:3])
sys.path[:0] = list(
    map(str, (source, BACK / "tests/smoke", HERE.with_name("phase-8.01")))
)
from verify_phase3 import isolate

isolate(work / "profile", False)
start = time.perf_counter()
from nanobot import server

elapsed = lambda at: (time.perf_counter() - at) * 1000
row = {"server_import_ms": elapsed(start)}
assert Path(server.__file__).resolve().is_relative_to(source)
import httpx
import uvicorn
from nanobot.config.loader import load_config, save_config
from nanobot.config.schema import Config
from win_memory import memory


async def run():
    docs = work / "docs"
    docs.mkdir()
    history = work / "history"
    history.mkdir()
    (docs / "note.txt").write_text("Synthetic note", encoding="utf8")
    config = Config()
    config.agents.defaults.workspace = str(docs)
    selected = work / "config.json"
    save_config(config, selected)
    app = server.create_app(
        configured=True,
        config_reader=lambda: load_config(selected, strict=True),
        history_directory=history,
    )
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
        instance = uvicorn.Server(
            uvicorn.Config(
                app, access_log=False, log_level="warning", timeout_graceful_shutdown=5
            )
        )
        serving = asyncio.create_task(instance.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(20):
                while not instance.started:
                    if serving.done():
                        await serving
                        raise RuntimeError("Server exited during startup")
                    await asyncio.sleep(0.001)
            row["http_ready_clock"] = time.perf_counter()
            row["cpu_ready_ms"] = time.process_time() * 1000
            row.update(memory())
            row["sdk_at_readiness"] = "openai" in sys.modules
            async with httpx.AsyncClient(
                base_url=origin, headers={"Origin": origin}, trust_env=False
            ) as client:

                async def request(name, method, path, **kwargs):
                    before = time.perf_counter()
                    reply = await client.request(method, path, **kwargs)
                    reply.raise_for_status()
                    value = reply.json()
                    row[name] = elapsed(before)
                    return value

                assert (await client.get("/health")).status_code == 401
                token = await request(
                    "pair_ms",
                    "POST",
                    "/session",
                    json={"code": app.state.sessions.code},
                )
                client.headers["Authorization"] = "Bearer " + token["token"]
                health = await request("health_request_ms", "GET", "/health")
                assert health["status"] == "ok" and not health["agent_ready"]
                row["authenticated_health_clock"] = time.perf_counter()
                listing = await request(
                    "workspace_ms", "GET", "/workspace/files?page_size=20"
                )
                assert listing["entries"][0]["name"] == "note.txt"
                row["files_workflow_clock"] = time.perf_counter()
                assert (
                    await request("conversation_ms", "GET", "/library/conversations")
                    == []
                )
                conversation = await request(
                    "create_ms",
                    "POST",
                    "/library/conversations",
                    json={"title": "Fixture"},
                )
                assert (
                    await request(
                        "memory_ms",
                        "GET",
                        f"/library/conversations/{conversation['id']}/memory",
                    )
                    == []
                )
                await request("task_history_ms", "GET", "/task-history")
                doc = await request(
                    "document_ms",
                    "GET",
                    "/workspace/files/read?path=note.txt&preview=true",
                )
                assert doc["text"] == "Synthetic note"
                config.agents.defaults.provider = "custom"
                save_config(config, selected)
                result = await request("first_enable_ms", "POST", "/config/reload")
                assert result["status"] == "reloaded" and "openai" in sys.modules
                assert app.state.runtime.routing_ready
                for key in ("first_tool_ms", "warm_tool_ms"):
                    before = time.perf_counter()
                    assert "Synthetic note" in await app.state.agent.tools.execute(
                        "read_file", {"path": "note.txt"}
                    )
                    row[key] = elapsed(before)
                    if key == "first_tool_ms":
                        row["provider_workflow_clock"] = time.perf_counter()
                provider = app.state.runtime.binding.provider
                await request("warm_reload_ms", "POST", "/config/reload")
                assert app.state.runtime.binding.provider is provider
                row.update({"warm_" + key: value for key, value in memory().items()})
                row["cpu_workflow_ms"] = time.process_time() * 1000
        finally:
            before = time.perf_counter()
            instance.should_exit = True
            await serving
            row["shutdown_ms"] = elapsed(before)
    assert app.state.history.lease is None and app.state.runtime is None


asyncio.run(run())
print(json.dumps(row))
