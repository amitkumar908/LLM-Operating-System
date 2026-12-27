"""One-use human decisions. The agent has no route to this authority."""
import hashlib
import os
import secrets
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from tempfile import NamedTemporaryFile
from time import monotonic, time
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from nanobot.api import file_runs
from nanobot.api.security import require_owner
from nanobot.api.workspace import workspace_errors
from nanobot.permissions import integrations
from nanobot.permissions.policy import C, Decision, audit_request, decide
from nanobot.permissions.workspace import check_name

router = APIRouter()
ACTION_LIMIT = 32_768
TTL = 120
OPS = {"create": C.FILE_CREATE, "edit": C.FILE_EDIT, "rename": C.FILE_RENAME,
       "enable": C.CONNECT, "send": C.CLOUD_DOCUMENT}


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    origin: str | None = Field(default=None, min_length=1, max_length=128)
    operation: Literal["create", "edit", "rename", "enable", "send"]
    target: str = Field(min_length=1, max_length=255)
    content: str | None = Field(default=None, max_length=ACTION_LIMIT)
    destination: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def arguments(self):
        if self.origin and self.operation not in file_runs.FILES:
            raise ValueError("Only a rehearsal file task can link a conversation")
        if (self.content is not None) != (self.operation in {"create", "edit"}):
            raise ValueError("Invalid content")
        if (self.destination is not None) != (self.operation == "rename"):
            raise ValueError("Invalid destination")
        return self


class Receipt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approval: str = Field(min_length=1, max_length=80)


@dataclass(frozen=True)
class Pending:
    owner: str
    workspace: object
    action: Action
    snapshot: tuple
    approval: str
    expires: float


def authority(state, action):
    if action.operation == "enable" and action.target not in (
        {"local-status", "cloud"} if state.configured else {"local-status"}
    ):
        return Decision.DENY
    return decide(OPS[action.operation], operator=True, configured=state.configured, rehearsal=state.rehearsal,
                  connected="cloud" in state.enabled)


def snapshot(state, action, *, credential=None):
    op = action.operation
    if op == "enable":
        if state.boundary.identity is not None:
            state.boundary.pin()
        return (integrations.active(state, action.target),), "", ""
    ws = state.boundary
    if op != "send":
        for name in filter(None, (action.target, action.destination)):
            check_name(name)
            if "/" in name or "\\" in name:
                raise PermissionError("Rehearsal supports files in its root")
    path = ws.path(action.target, missing=op == "create")
    if op == "create" and path.exists():
        raise HTTPException(409, "Target already exists")
    if op == "rename" and ws.path(action.destination, missing=True).exists():
        raise HTTPException(409, "Destination already exists")
    before = b"" if op == "create" else ws.read(action.target, ACTION_LIMIT)
    version = None
    if op != "create":
        info = path.stat()
        version = (info.st_dev, info.st_ino, info.st_mtime_ns, before)
    old = before.decode("utf-8")
    after = action.content if action.content is not None else old
    if len(after.encode()) > ACTION_LIMIT:
        raise ValueError("Action too large")
    if op == "send":
        key = state.config_reader().providers.openai.api_key if credential is None else credential
        if not key:
            raise HTTPException(409, "Cloud credential unavailable")
        version = (version, hashlib.sha256(key.encode()).digest(), integrations.CLOUD)
    return (version,), old, after


def changed_text(before, after):
    """Represent the difference as one exact replacement without quadratic diffing."""
    start = 0
    common = min(len(before), len(after))
    while start < common and before[start] == after[start]:
        start += 1
    end = 0
    while end < common - start and before[-end - 1] == after[-end - 1]:
        end += 1
    return {"offset": start, "removed": before[start:len(before) - end], "inserted": after[start:len(after) - end]}


CONSEQUENCES = {"create": "Create a new rehearsal file.", "edit": "Replace the entire rehearsal file.",
                "rename": "Move the rehearsal file to the named unused destination.",
                "enable": "Enable this integration for this server lifetime.",
                "send": "Send the displayed text using the configured cloud credential."}


@router.post("/actions")
async def preview(action: Action, request: Request):
    s = request.app.state
    decision = authority(s, action)
    run = audit_request.get() or uuid4().hex
    with workspace_errors(), s.audit.operation(OPS[action.operation], decision, "preview", run):
        from nanobot.api.library import storage
        from nanobot.api.runs import request_key
        from nanobot.session import run_store as repo

        now = monotonic()
        for key, existing in list(s.approvals.items()):
            if existing.expires <= now:
                file_runs.invalidate(s, key, existing)
        is_file = action.operation in file_runs.FILES
        with storage(request):
            if is_file:
                if s.runs.stopping:
                    raise HTTPException(503, "Server stopping")
                if action.origin:
                    if action.origin.startswith("@"):
                        raise HTTPException(422, "Select a saved conversation")
                    s.history.get(action.origin)
                run, fresh = file_runs.admit(s, request_key(request, None), action, TTL)
                if not fresh:
                    if previous := s.approvals.get(run):
                        return show(run, previous, request)
                    return {"run": run, "status": repo.view(s.history, run)["status"]}
            try:
                if len(s.approvals) >= 32:
                    raise HTTPException(429, "Too many pending approvals")
                version, _, _ = snapshot(s, action)
                item = Pending(request.state.owner, s.boundary, action, version, secrets.token_urlsafe(24), now + TTL)
                if is_file:
                    with s.history.tx(True) as db:
                        db.execute("INSERT INTO approval_record VALUES(?,?,?,?,?)",
                                   (run, action.operation, action.target, action.destination, action.origin))
                        db.execute("UPDATE run SET status='awaiting_approval' WHERE id=?", (run,))
                s.approvals[run] = item
                preview = show(run, item, request)
                if not is_file:
                    s.sessions.notices.record(run, "pending")
                return preview
            except BaseException:
                if is_file:
                    repo.move(s.history, run, "failed", error="invalid_preview")
                s.approvals.pop(run, None)
                raise


def show(run, item, request):
    require_owner(request)
    if item.owner != request.state.owner or item.expires <= monotonic():
        raise HTTPException(410, "Approval expired")
    action = item.action
    state = request.app.state
    if item.workspace is not state.boundary or authority(state, action) != Decision.REQUIRE_APPROVAL:
        raise HTTPException(409, "Approval unavailable in this workspace or profile")
    if action.operation in file_runs.FILES:
        with request.app.state.history.tx() as db:
            if not db.execute("SELECT 1 FROM run WHERE id=? AND status='awaiting_approval'", (run,)).fetchone():
                raise HTTPException(410, "Approval unavailable")
    with workspace_errors():
        current, before, after = snapshot(state, action)
        if current != item.snapshot:
            raise HTTPException(409, "Preview changed")
    cloud = asdict(integrations.CLOUD) if action.operation == "send" else None
    consequence = CONSEQUENCES[action.operation]
    if cloud:
        consequence = f"Send the displayed text to {cloud['provider']} at {cloud['endpoint']} using {cloud['model']}."
    return {"run": run, "approval": item.approval, "operation": action.operation, "target": action.target,
            "destination": action.destination, "before": before, "after": after,
            "before_bytes": len(before.encode()), "after_bytes": len(after.encode()),
            "requested_at": time() + item.expires-monotonic()-TTL,
            "expires_at": time() + max(0, item.expires-monotonic()),
            "source_version": hashlib.sha256(before.encode()).hexdigest() if action.operation in {"edit","rename","send"} else None,
            "change": changed_text(before, after), "consequence": consequence, "cloud": cloud}


@router.get("/runs/{rid}/approval")
def approval(rid: str, request: Request):
    item = request.app.state.approvals.get(rid)
    if not item:
        raise HTTPException(404, "Pending approval unavailable")
    return show(rid, item, request)


def apply_file(ws, action, text):
    path = ws.path(action.target, missing=action.operation == "create")
    if action.operation == "rename":
        dest = ws.path(action.destination, missing=True)
        if validate := file_runs.before_publish.get():
            validate()
        if os.name == "nt":
            path.rename(dest)  # Windows refuses replacement.
        else:
            os.link(path, dest)
            path.unlink()
        return
    temp = None
    try:
        # Rehearsal roots are created by this application. Stage on the same volume,
        # outside the document tree, so a process exit cannot expose a partial document.
        ws.pin()
        with NamedTemporaryFile(dir=ws.root.parent, prefix=".action-", delete=False) as file:
            temp = ws.root.parent / os.path.basename(file.name)
            file.write(text.encode())
            file.flush()
            os.fsync(file.fileno())
        ws.pin()
        if validate := file_runs.before_publish.get():
            validate()
        if action.operation == "create":
            os.link(temp, path)  # No overwrite, including after a concurrent create.
        else:
            temp.replace(path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


@contextmanager
def external_decision(state, run, item, choice):
    if item.action.operation in file_runs.FILES:
        yield
        return
    session = state.sessions.notices
    try:
        yield
    except Exception as exc:
        if isinstance(exc, HTTPException) and exc.status_code == 410:
            session.record(run, "expired")
        elif choice == "approve":
            session.record(run, "operation_unconfirmed")
        raise
    else:
        session.record(run, {"approve": "operation_completed", "reject": "rejected",
                             "cancel": "cancelled"}[choice])


@router.post("/actions/{run}/{choice}")
async def resolve(run: str, choice: Literal["approve", "reject", "cancel"], receipt: Receipt, request: Request):
    s = request.app.state
    item = s.approvals.get(run)
    if (not item or item.owner != request.state.owner
            or not receipt.approval.isascii() or not secrets.compare_digest(receipt.approval, item.approval)):
        s.audit.record(C.UNKNOWN, Decision.DENY, "receipt", "denied")
        raise HTTPException(409, "Approval unavailable")
    del s.approvals[run]  # No await between lookup, comparison, removal and file effect.
    op = item.action.operation
    decision = authority(s, item.action)
    from nanobot.api.library import storage

    with external_decision(s, run, item, choice), storage(request), file_runs.consume(s, run, item, choice), s.audit.operation(OPS[op], decision, choice, run, approved=choice == "approve"):
        if item.workspace is not s.boundary:
            raise HTTPException(409, "Workspace changed")
        if item.expires <= monotonic():
            raise HTTPException(410, "Approval expired")
        if op in file_runs.FILES and item.action.origin:
            s.history.get(item.action.origin)
        if choice != "approve":
            return {"status": choice}
        if decision != Decision.REQUIRE_APPROVAL:
            raise PermissionError()
        credential = s.config_reader().providers.openai.api_key if op == "send" else None
        version, _, after = snapshot(s, item.action, credential=credential)
        if version != item.snapshot:
            raise HTTPException(409, "Preview changed")
        if op == "enable":
            async with s.integration_lock:
                require_owner(request)
                if item.expires <= monotonic():
                    raise HTTPException(410, "Approval expired")
                if (integrations.active(s, item.action.target),) != item.snapshot:
                    raise HTTPException(409, "Integration state changed")
                await integrations.enable(s, item.action.target, validate_owner=lambda: require_owner(request))
        elif op == "send":
            return {"status": "sent", "response": await integrations.send_document(s, after, credential)}
        else:
            def revalidate():
                require_owner(request)
                if item.expires <= monotonic() or snapshot(s, item.action)[0] != item.snapshot:
                    raise HTTPException(409, "Preview changed or expired")

            file_runs.apply(s, run, item, after, apply_file, revalidate)
        return {"status": "applied"}


@router.get("/audit")
def audit(request: Request):
    audit = request.app.state.audit
    with audit.operation(C.AUDIT_READ, decide(C.AUDIT_READ, operator=True), "audit"):
        return audit.snapshot()
