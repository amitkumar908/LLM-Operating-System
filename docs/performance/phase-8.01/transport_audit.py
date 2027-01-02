"""Compare same-request server timing with client wall time on a kept-alive loopback connection."""

import asyncio
import time
from unittest.mock import patch

import httpx
import uvicorn
from bench import stats
from fastapi import Request
from nanobot.api.application import create_app
from phase2 import serve


def run(root):
    docs = root / "private-documents"
    docs.mkdir()
    app = create_app(workspace=docs, history_directory=root / "history")
    observed = {}
    original = uvicorn.Server

    def observe(config):
        server = original(config)
        observed["state"] = server.server_state
        return server

    @app.middleware("http")
    async def timing(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Fixture-Ms"] = str((time.perf_counter() - start) * 1000)
        response.headers["X-Fixture-Tasks"] = str(len(asyncio.all_tasks()))
        return response

    client_ms = []
    server_ms = []
    residual = []
    with (
        patch.object(uvicorn, "Server", observe),
        serve(app) as origin,
        httpx.Client(base_url=origin, headers={"Origin": origin}, trust_env=False) as c,
    ):
        session = c.post("/session", json={"code": app.state.sessions.code})
        session.raise_for_status()
        c.headers["Authorization"] = "Bearer " + session.json()["token"]
        for i in range(31):
            start = time.perf_counter()
            reply = c.get("/health")
            reply.raise_for_status()
            reply.json()
            wall = (time.perf_counter() - start) * 1000
            server = float(reply.headers["X-Fixture-Ms"])
            if i:
                client_ms.append(wall)
                server_ms.append(server)
                residual.append(wall - server)
        active = len(observed["state"].connections)
        tasks = int(reply.headers["X-Fixture-Tasks"])
    assert (
        not observed["state"].connections and not app.state.history.active_transactions
    )
    return {
        "client_including_parse_ms": stats(client_ms),
        "server_through_headers_ms": stats(server_ms),
        "residual_ms": stats(residual),
        "keep_alive_connections": active,
        "connections_after_shutdown": 0,
        "event_loop_tasks_during_request": tasks,
        "conditions": "One warm-up then 30 serial real TCP requests. Residual includes transfer, scheduling, middleware tail and client decode; it is not pure network latency.",
    }
