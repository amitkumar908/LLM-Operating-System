"""Loopback admission, body limits and one-use terminal pairing."""
import asyncio
import hmac
import re
import secrets
import sys
from time import monotonic
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

from nanobot.permissions.policy import C, Decision, audit_request

router = APIRouter()
MAX_BODY = 256 * 1024
DEV_ORIGINS = frozenset({"http://127.0.0.1:5173", "http://localhost:5173"})
HOST = re.compile(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::[1-9][0-9]{0,4})?")


class Sessions:
    def __init__(self):
        from nanobot.api.desktop_notices import SessionNotices

        self.notices = SessionNotices()
        self.token = ""
        self.until = 0.0
        self.owner = secrets.token_hex(16)
        self.issue_code()

    def issue_code(self):
        self.code = secrets.token_urlsafe(32)
        self.pair_until = monotonic() + 600
        if sys.stderr.isatty():
            print(f"Local pairing code (one use, ten minutes): {self.code}", file=sys.stderr)

    def valid(self, header):
        return bool(self.token and monotonic() < self.until and header.isascii()
                    and hmac.compare_digest(header, f"Bearer {self.token}"))


class Pair(BaseModel):
    code: str = Field(min_length=1, max_length=80)


def require_owner(request: Request):
    sessions = request.app.state.sessions
    if request.state.owner != sessions.owner or not sessions.valid(request.headers.get("authorization", "")):
        raise HTTPException(401, "Session expired")


@router.post("/session")
async def pair(body: Pair, request: Request):
    sessions = request.app.state.sessions
    if not (sessions.code and monotonic() < sessions.pair_until and body.code.isascii()
            and hmac.compare_digest(sessions.code, body.code)):
        request.app.state.audit.record(C.PAIR, Decision.DENY, "session", "denied")
        raise HTTPException(401, "Pairing code invalid or expired")
    sessions.issue_code()
    from nanobot.api.desktop_notices import SessionNotices

    sessions.owner = secrets.token_hex(16)
    from nanobot.api.file_runs import invalidate

    state = request.app.state
    for rid, item in list(state.approvals.items()):
        invalidate(state, rid, item, error="session_replaced")
    sessions.notices = SessionNotices(state.history)
    sessions.token = secrets.token_urlsafe(32)
    sessions.until = monotonic() + 8 * 3600
    request.app.state.audit.record(C.PAIR, Decision.ALLOW, "session", "paired")
    return {"token": sessions.token}


class LocalAdmission:
    def __init__(self, app: ASGIApp, origins):
        self.app = app
        self.origins = origins

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        request_id = uuid4().hex
        host = headers.get("host", "").lower()
        async def deny(status, detail):
            audit = scope["app"].state.audit
            audit.record(C.UNKNOWN, Decision.DENY, "admission", "denied", request_id=request_id)
            await JSONResponse({"detail": detail}, status, headers={
                "Cache-Control": "no-store", "X-Request-ID": request_id})(scope, receive, send)
        if len(headers.getlist("host")) != 1 or not HOST.fullmatch(host):
            return await deny(400, "Untrusted host")
        peer = scope.get("client")
        if not peer or peer[0] not in {"127.0.0.1", "::1"}:
            return await deny(403, "Local connections only")
        origin = headers.get("origin")
        unsafe = scope["method"] not in {"GET", "HEAD"}
        if (unsafe or origin is not None) and (len(headers.getlist("origin")) != 1 or
                origin not in self.origins | {f"http://{host}"}):
            return await deny(403, "Trusted origin required")
        path = scope["path"]
        asset = not unsafe and (path in {"/", "/index.html", "/favicon.ico"} or path.startswith("/assets/"))
        protected = not asset and path != "/session"
        sessions = scope["app"].state.sessions
        if protected and (len(headers.getlist("authorization")) != 1 or not sessions.valid(headers.get("authorization", ""))):
            return await deny(401, "Pair with the local server")
        if unsafe:
            chunks = bytearray()
            try:
                async with asyncio.timeout(15):
                    while True:
                        msg = await receive()
                        if msg["type"] == "http.disconnect":
                            return
                        body = msg.get("body", b"")
                        if len(chunks) + len(body) > MAX_BODY:
                            return await deny(413, "Request exceeds byte limit")
                        chunks.extend(body)
                        if not msg.get("more_body"):
                            break
            except TimeoutError:
                return await deny(408, "Request body timed out")
            async def replay():
                nonlocal chunks
                if chunks is not None:
                    body, chunks = bytes(chunks), None
                    return {"type": "http.request", "body": body, "more_body": False}
                return await receive()
        if protected:
            if not sessions.valid(headers.get("authorization", "")):
                return await deny(401, "Session expired")
            scope.setdefault("state", {})["owner"] = sessions.owner

        async def protected_send(message):
            if message["type"] == "http.response.start":
                message["headers"] = list(message["headers"]) + [
                    (b"x-request-id", request_id.encode("ascii")),
                    (b"cache-control", b"no-store"), (b"x-content-type-options", b"nosniff"),
                    (b"referrer-policy", b"no-referrer"), (b"x-frame-options", b"DENY")]
            await send(message)
        token = audit_request.set(request_id)
        try:
            await self.app(scope, replay if unsafe else receive, protected_send)
        finally:
            audit_request.reset(token)
