"""One fresh process per observation; stdout contains markers and aggregate timings only."""

print("started", flush=True)

import asyncio
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [
    str(HERE),
    str(ROOT / "llm-os"),
    str(ROOT / "llm-os/tests"),
    str(ROOT / "llm-os/tests/smoke"),
]
from verify_phase3 import isolate

work = Path(sys.argv[1])
isolate(work / "profile", True)
t = time.perf_counter
start = t()
from nanobot import server

result = {"server_import_ms": (t() - start) * 1000}
from nanobot.api import lifecycle
from nanobot.config.loader import load_config, save_config
from phase2_support import FixtureProvider, configuration, paired_client
from win_memory import memory


async def measure():
    docs = work / "docs"
    docs.mkdir()
    history = work / "database"
    history.mkdir()
    cfg = work / "settings.json"
    save_config(configuration(docs), cfg)

    def reader():
        start = t()
        conf = load_config(cfg, strict=True)
        result["config_read_validate_ms"] = (t() - start) * 1000
        return conf

    activate = lifecycle.activate

    async def observed(*args, **kw):
        start = t()
        await activate(*args, **kw)
        result["runtime_activate_ms"] = (t() - start) * 1000

    lifecycle.activate = observed
    init = lifecycle.History.initialize

    def init_history(store):
        start = t()
        value = init(store)
        result.setdefault("first_history_init_ms", (t() - start) * 1000)
        return value

    lifecycle.History.initialize = init_history
    start = t()
    app = server.create_app(
        configured=True,
        config_reader=reader,
        provider_factory=lambda _: FixtureProvider(),
        history_directory=history,
    )
    result["app_factory_ms"] = (t() - start) * 1000
    lifespan = app.router.lifespan_context(app)
    start = t()
    await lifespan.__aenter__()
    try:
        result["lifespan_ready_ms"] = (t() - start) * 1000
        async with paired_client(app) as client:
            start = t()
            (await client.get("/health")).raise_for_status()
            result["health_clock"] = t()
            result["paired_health_asgi_ms"] = (t() - start) * 1000
        result.update(memory())
    finally:
        start = t()
        await lifespan.__aexit__(None, None, None)
        result["lifespan_shutdown_ms"] = (t() - start) * 1000
    assert app.state.history.lease is None


asyncio.run(measure())
print(json.dumps(result), flush=True)
