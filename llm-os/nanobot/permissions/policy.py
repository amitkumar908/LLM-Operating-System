"""Fixed capability policy shared by adapters. Audit fields contain no user input."""
import asyncio
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from enum import StrEnum, auto
from threading import Lock
from time import monotonic, time
from uuid import uuid4

from loguru import logger

audit_request = ContextVar("audit_request", default=None)


class Capability(StrEnum):
    PAIR = auto()
    FILE_LIST = auto()
    FILE_READ = auto()
    FILE_CREATE = auto()
    FILE_EDIT = auto()
    FILE_RENAME = auto()
    FILE_DELETE = auto()
    PROCESS_EXECUTION = auto()
    NETWORK_ACCESS = auto()
    EXTERNAL_UPLOAD = auto()
    MESSAGE_SEND = auto()
    CONFIG_READ = auto()
    CONFIG_UPDATE = auto()
    AUDIT_READ = auto()
    HEALTH_READ = auto()
    DELEGATE = auto()
    SCHEDULE = auto()
    CONNECT = auto()
    CLOUD_DOCUMENT = auto()
    LOCAL_MODEL = auto()
    CONNECTOR_STATUS = auto()
    UNKNOWN = auto()


class Decision(StrEnum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"


class UncertainOutcomeError(Exception):
    """The executor cannot confirm the final state of an external operation."""


C = Capability
TOOL_CAPABILITIES = {
    "mcp_local_status_status": C.CONNECTOR_STATUS,
    "spawn": C.DELEGATE, "cron": C.SCHEDULE, "rename_file": C.FILE_RENAME, "delete_file": C.FILE_DELETE,
    "list_dir": C.FILE_LIST, "read_file": C.FILE_READ, "write_file": C.FILE_CREATE,
    "edit_file": C.FILE_EDIT, "exec": C.PROCESS_EXECUTION, "web_fetch": C.NETWORK_ACCESS,
    "web_search": C.NETWORK_ACCESS, "message": C.MESSAGE_SEND, "cloud_sync": C.EXTERNAL_UPLOAD,
}
WRITES = {C.FILE_CREATE, C.FILE_EDIT, C.FILE_RENAME}


def decide(capability, *, operator=False, configured=False, rehearsal=False, connected=False):
    if capability in (C.FILE_LIST, C.FILE_READ, C.LOCAL_MODEL):
        return Decision.ALLOW
    if capability == C.CONNECTOR_STATUS and connected:
        return Decision.ALLOW
    if operator and configured and capability in (C.CONFIG_READ, C.CONFIG_UPDATE):
        return Decision.ALLOW
    if operator and capability in (C.AUDIT_READ, C.HEALTH_READ):
        return Decision.ALLOW
    if operator and (capability == C.CONNECT or (capability == C.CLOUD_DOCUMENT and configured and connected)
                     or (capability in WRITES and rehearsal)):
        return Decision.REQUIRE_APPROVAL
    return Decision.DENY


class Audit:
    def __init__(self):
        self.events = deque(maxlen=512)
        self.lock = Lock()

    @contextmanager
    def operation(self, capability, decision, resource="workspace", request_id=None, *, approved=False):
        started = monotonic()
        result, failure = {"reject": "rejected", "cancel": "cancelled", "preview": "previewed"}.get(resource, "ok"), None
        try:
            if decision == Decision.DENY or (decision == Decision.REQUIRE_APPROVAL and not approved
                                             and resource not in {"preview", "reject", "cancel"}):
                raise PermissionError("Operation requires owner authorization")
            yield
        except BaseException as exc:
            result, failure = "failed", type(exc).__name__
            if isinstance(exc, PermissionError):
                decision = Decision.DENY
            if isinstance(exc, UncertainOutcomeError) or (
                isinstance(exc, asyncio.CancelledError) and capability == C.CLOUD_DOCUMENT and approved
            ):
                result = "uncertain"
            elif isinstance(exc, asyncio.CancelledError):
                result = "cancelled"
            raise
        finally:
            self.record(capability, decision, resource, result, request_id=request_id, failure=failure,
                        duration_ms=round((monotonic() - started) * 1000))

    def record(self, capability, decision, resource, result, *, request_id=None, failure=None, duration_ms=0):
        event = dict(timestamp=time(), request_id=request_id or audit_request.get() or uuid4().hex,
                     capability=capability.value, resource=resource, decision=decision.value, result=result,
                     failure=failure, duration_ms=duration_ms)
        try:
            with self.lock:
                self.events.append(event)
        except (OSError, MemoryError):
            logger.warning("Audit event unavailable")

    def snapshot(self):
        with self.lock:
            return list(self.events)
