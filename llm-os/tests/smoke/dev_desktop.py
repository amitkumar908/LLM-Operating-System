"""A local Vite child and an exclusive backend port for one test fixture."""

import os
import shutil
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from nanobot.api.security import LocalAdmission


def reserve(port):
    sock = socket.socket()
    try:
        if os.name == "nt":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind(("127.0.0.1", port))
        return sock
    except OSError:
        sock.close()
        raise


class DevDesktop:
    def __init__(self, listener):
        self.listener = listener
        self.port = listener.getsockname()[1]
        self.origin = ""

    @contextmanager
    def serve(self, app):
        from phase2 import serve

        # Same exact-origin policy as create_app(trusted_origins=...), before ASGI startup.
        admission = next(m for m in app.user_middleware if m.cls is LocalAdmission)
        admission.kwargs["origins"] = frozenset({self.origin})
        try:
            with serve(app, listener=self.listener):
                yield self.origin
        finally:
            # While the backend is offline, refuse connections and keep its address allocated.
            self.listener = reserve(self.port)


@contextmanager
def development_desktop():
    frontend = Path(__file__).resolve().parents[3] / "os_frontend"
    fixture = DevDesktop(reserve(0))
    try:
        with tempfile.TemporaryDirectory(prefix="vite-fixture-") as directory:
            ready = Path(directory) / "ready"
            with subprocess.Popen(
                [shutil.which("node"), "tests/dev-server.mjs", str(fixture.port), str(ready)],
                stdin=subprocess.PIPE,
                cwd=frontend,
                stdout=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ) as process:
                try:
                    deadline = time.monotonic() + 10
                    while process.poll() is None and time.monotonic() < deadline:
                        if ready.exists() and (port := ready.read_text().strip()):
                            fixture.origin = "http://127.0.0.1:" + str(int(port))
                            break
                        time.sleep(0.03)
                    else:
                        raise RuntimeError("Isolated Vite fixture did not start")
                    yield fixture
                finally:
                    process.stdin.close()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.terminate()
                        process.wait(timeout=5)
                        raise
    finally:
        fixture.listener.close()
