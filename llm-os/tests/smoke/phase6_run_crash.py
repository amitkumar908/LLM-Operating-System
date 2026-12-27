"""Crash a dedicated local child at durable execution and recovery boundaries."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

BACKEND = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(BACKEND), str(BACKEND / "tests")]


async def child(root, key, stage):
    from phase2_support import FixtureProvider, client_for

    from nanobot.api.application import create_app
    from nanobot.providers.base import LLMResponse
    from nanobot.session import run_store

    provider = FixtureProvider()

    async def chat(**kwargs):
        with (root / "calls").open("a") as file:
            file.write("1\n")
        if stage == "provider":
            os._exit(74)
        return LLMResponse("Committed synthetic response")

    provider.chat = chat
    if stage == "recovery":
        original = run_store.recover

        def interrupt(db, boundary):
            original(db, boundary)
            os._exit(74)

        run_store.recover = interrupt
    app = create_app(
        workspace=root / "docs", history_directory=root / "history", local_provider=provider
    )
    async with client_for(app) as c:
        cid = (await c.post("/library/conversations", json={"title": "Crash review"})).json()["id"]
        (root / "cid").write_text(cid)
        if stage == "admission":
            original = run_store.admit

            def stop(*args, **kwargs):
                original(*args, **kwargs)
                os._exit(74)

            run_store.admit = stop
        if stage == "delivery":
            original = app.state.history.finish

            def stop(*args, **kwargs):
                original(*args, **kwargs)
                os._exit(74)

            app.state.history.finish = stop
        await c.post(
            f"/library/conversations/{cid}/turns",
            json={"prompt": "Crash fixture", "client_id": key},
        )


@pytest.mark.parametrize("stage", ["admission", "provider", "delivery"])
async def test_real_run_crash_and_recovery_transaction(tmp_path, stage):
    from phase2_support import FixtureProvider, client_for

    from nanobot.api.application import create_app

    key = str(uuid4())
    (tmp_path / "docs").mkdir()
    for point in (stage, "recovery"):
        result = await asyncio.to_thread(
            subprocess.run, [sys.executable, "-I", __file__, str(tmp_path), key, point], timeout=20
        )
        assert result.returncode == 74
    cid = (tmp_path / "cid").read_text()
    for _ in range(2):
        app = create_app(
            workspace=tmp_path / "docs",
            history_directory=tmp_path / "history",
            local_provider=FixtureProvider(),
        )
        async with client_for(app) as c:
            url = f"/conversations/{cid}/runs"
            data = (await c.post(url, json={"prompt": "Crash fixture", "client_id": key})).json()
            assert data["status"] == ("completed" if stage == "delivery" else "interrupted")
            assert len((await c.get(url)).json()) == 1
            events = (await c.get("/runs/" + data["id"] + "/events")).json()
            assert sum(e["kind"] == data["status"] for e in events) == 1
            assert (
                len(app.state.history.page(cid))
                == {"admission": 0, "provider": 1, "delivery": 2}[stage]
            )
    if stage == "admission":
        assert not (tmp_path / "calls").exists()
    else:
        assert (tmp_path / "calls").read_text().splitlines() == ["1"]


if __name__ == "__main__":
    asyncio.run(child(Path(sys.argv[1]), sys.argv[2], sys.argv[3]))
