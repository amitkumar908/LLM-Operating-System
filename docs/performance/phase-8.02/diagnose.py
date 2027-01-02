"""Exercise cold reload, interrupted SDK imports and shutdown in fresh isolated arms."""

import asyncio
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
BACK = HERE.parents[2] / "llm-os"


async def exercise(source, work, fault):
    sys.path[:0] = list(map(str, (source, BACK / "tests", BACK / "tests/smoke")))
    from verify_phase3 import isolate

    isolate(work / "profile", False)
    from nanobot import runtime, server
    from nanobot.api import lifecycle
    from nanobot.config.loader import load_config, save_config
    from phase2_support import configuration, paired_client

    assert Path(runtime.__file__).resolve().is_relative_to(source)
    docs = work / "documents"
    docs.mkdir()
    cfg = configuration(docs)
    path = work / "settings.json"
    save_config(cfg, path)
    store = work / "history"
    store.mkdir()
    result = {}
    failures = []
    built = []
    activation = []
    construction = []
    config_reads = []
    history_init = []
    factory = runtime.make_provider
    activate = lifecycle.activate
    init = lifecycle.History.initialize

    def measured(fn, times, *args, **kwargs):
        at = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            times.append((time.perf_counter() - at) * 1000)

    def reader():
        return measured(load_config, config_reads, path, strict=True)

    def make(config):
        try:
            provider = measured(factory, construction, config)
        except Exception as exc:
            failures.append(type(exc).__name__)
            raise
        built.append(provider)
        return provider

    async def start(*args, **kwargs):
        at = time.perf_counter()
        try:
            await activate(*args, **kwargs)
        finally:
            activation.append((time.perf_counter() - at) * 1000)

    class Missing:
        def find_spec(self, fullname, path, target=None):
            if fullname == fault:
                raise ModuleNotFoundError(f"Simulated missing {fault}", name=fault)

    blocker = Missing()
    assert "openai" not in sys.modules
    sys.meta_path.insert(0, blocker)
    with (
        patch.object(runtime, "make_provider", make),
        patch.object(lifecycle, "activate", start),
        patch.object(
            lifecycle.History,
            "initialize",
            lambda self: measured(init, history_init, self),
        ),
    ):
        app = server.create_app(
            configured=True,
            config_reader=reader,
            provider_factory=make,
            history_directory=store,
        )
        async with app.router.lifespan_context(app), paired_client(app) as client:
            health = (await client.get("/health")).json()
            result["unselected_health"] = health["status"]
            assert not health["agent_ready"]
            cfg.agents.defaults.provider = "custom"
            cfg.providers.custom.api_base = "http://127.0.0.1:1/v1"
            save_config(cfg, path)
            invalid = await client.post("/config/reload")
            assert invalid.status_code == 422 and app.state.runtime is None
            cfg.providers.custom.api_base = None
            save_config(cfg, path)
            if fault != "healthy":
                reply = await client.post("/config/reload")
                assert (
                    reply.status_code == 422
                    and reply.json()["detail"] == "Cannot initialize selected provider"
                )
                assert app.state.runtime is None and not built
                result["selected_failure"] = reply.status_code
            sys.meta_path.remove(blocker)
            delays = []

            async def heartbeat():
                while True:
                    at = time.perf_counter()
                    await asyncio.sleep(0.005)
                    delays.append(max(0, (time.perf_counter() - at) * 1000 - 5))

            pulse = asyncio.create_task(heartbeat())
            await asyncio.sleep(0)
            try:
                replies = await asyncio.gather(
                    *(client.post("/config/reload") for _ in range(4))
                )
                await asyncio.sleep(0.01)
            finally:
                pulse.cancel()
                await asyncio.gather(pulse, return_exceptions=True)
            assert all(r.status_code == 200 for r in replies)
            assert len(built) == 1 and len(app.state.runtime.tasks) == 2
            result["max_5ms_loop_lateness_ms"] = max(delays)
            assert (await client.get("/health")).json()["agent_ready"]
        assert app.state.history.lease is None and built[0]._client.is_closed()
        async with app.router.lifespan_context(app), paired_client(app) as client:
            assert (await client.get("/health")).json()["agent_ready"]
        assert (
            len(built) == 2
            and built[1]._client.is_closed()
            and app.state.history.lease is None
        )
    return dict(
        **result,
        factory_errors=failures,
        factory_attempts_ms=construction,
        activation_attempts_ms=activation,
        config_reads_ms=config_reads,
        history_init_ms=history_init,
        concurrent_requests=4,
        constructed_before_restart=1,
        constructed_after_restart=2,
    )


def main():
    sys.path.insert(0, str(HERE))
    from experiment import save, source_copy

    rows = []
    with tempfile.TemporaryDirectory(prefix="p802-diag-") as tmp:
        root = Path(tmp)
        for arm in ("baseline", "candidate"):
            source = source_copy(root, arm)
            for fault in ("healthy", "openai", "openai._client"):
                command = [
                    sys.executable,
                    "-I",
                    "-X",
                    "utf8",
                    __file__,
                    str(source),
                    str(root / (arm + fault)),
                    fault,
                ]
                output = subprocess.check_output(command, text=True, timeout=45)
                rows.append(
                    dict(
                        arm=arm,
                        fault=fault,
                        **json.loads(output.strip().splitlines()[-1]),
                    )
                )
    save("diagnostics.json", rows)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        main()
    else:
        print(
            json.dumps(
                asyncio.run(exercise(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]))
            )
        )
