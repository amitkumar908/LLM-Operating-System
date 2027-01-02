"""Extend the project's offline wheel smoke with both actual provider selection paths."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "llm-os/tests/smoke"))
import verify_phase4_install as install

CONFIGURED = """
from nanobot.config.schema import Config
from nanobot import runtime
assert Path(runtime.__file__).resolve().is_relative_to(environment)
async def configured_smoke():
    docs = root / "wheel-documents"
    docs.mkdir()
    history = root / "wheel-history"
    history.mkdir()
    config = Config()
    config.agents.defaults.workspace = str(docs)
    app = create_app(configured=True, config_reader=lambda: config, history_directory=history)
    origin = "http://127.0.0.1:8000"
    async with app.router.lifespan_context(app), httpx.AsyncClient(base_url=origin,
            headers={"Origin": origin}, transport=httpx.ASGITransport(app)) as client:
        assert (await client.get("/health")).status_code == 401
        token = (await client.post("/session", json={"code": app.state.sessions.code})).json()["token"]
        client.headers["Authorization"] = "Bearer " + token
        assert not (await client.get("/health")).json()["agent_ready"]
        config.agents.defaults.provider = "custom"
        assert (await client.post("/config/reload")).status_code == 200
        assert (await client.get("/health")).json()["agent_ready"]
        provider = app.state.runtime.binding.provider
    assert provider._client.is_closed() and app.state.history.lease is None
asyncio.run(configured_smoke())
print("Installed configured desktop opened, recovered and closed offline")
"""

if __name__ == "__main__":
    install.WHEEL_SMOKE += CONFIGURED
    sys.argv[1:] = ["wheel"]
    install.main()
