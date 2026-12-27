"""Persist rehearsal intent separately from ephemeral human authority."""

import time
from contextlib import contextmanager, suppress
from contextvars import ContextVar

from fastapi import HTTPException

from nanobot.session import run_store as repo

before_publish = ContextVar("rehearsal_before_publish", default=None)
FILES = {"create", "edit", "rename"}


def admit(state, key, action, ttl):
    try:
        return repo.admit(
            state.history,
            "@rehearsal",
            key,
            action.model_dump(exclude={'origin'} if not action.origin else set()),
            32,
            time.time() + ttl,
            None,
            None,
            internal=True,
        )
    except repo.BusyError:
        raise HTTPException(429, "Too many pending tasks") from None


def invalidate(state, rid, item, *, status="cancelled", error="approval_expired"):
    state.approvals.pop(rid, None)
    if item.action.operation not in FILES and error == "approval_expired" and item.owner == state.sessions.owner:
        state.sessions.notices.record(rid, "expired")
    if item.action.operation in FILES:
        with suppress(KeyError):
            repo.move(state.history, rid, status, error=error)


@contextmanager
def consume(state, rid, item, choice):
    """Consume authority first. Any subsequent validation failure has zero retry authority."""
    try:
        yield
    except BaseException as exc:
        if item.action.operation in FILES:
            # Only a pre-dispatch failure can still be awaiting approval.
            with state.history.tx(True) as db:
                db.execute(
                    "UPDATE run SET status='failed',error=? "
                    "WHERE id=? AND status='awaiting_approval'",
                    ('approval_expired' if isinstance(exc, HTTPException) and exc.status_code == 410 else 'preview_conflict', rid),
                )
        raise
    else:
        if item.action.operation in FILES and choice != "approve":
            repo.move(state.history, rid, "rejected" if choice == "reject" else "cancelled")


def apply(state, rid, item, after, executor, validate):
    op = item.action.operation
    version = item.snapshot[0]
    intent = {
        "run": rid,
        "operation": op,
        "target": item.action.target,
        "destination": item.action.destination,
        "before_hash": repo.digest(version[3]) if version else None,
        "after_hash": repo.digest(after.encode()),
        "device": str(version[0]) if version else None,
        "inode": str(version[1]) if version else None,
    }
    with state.history.tx(True) as db:
        if not db.execute(
            "UPDATE run SET status='running' WHERE id=? AND status='awaiting_approval'", (rid,)
        ).rowcount:
            raise HTTPException(409, "Approval already consumed")
        db.execute(
            "INSERT INTO file_intent VALUES(:run,:operation,:target,:destination,:before_hash,:after_hash,:device,:inode)",
            intent,
        )
        db.execute(
            "INSERT INTO run_event(run,kind,at) VALUES(?,'approval_accepted',?)", (rid, time.time())
        )
    try:
        validate()
    except BaseException:
        repo.move(state.history, rid, "failed", error="preview_conflict")
        raise
    token = before_publish.set(validate)
    try:
        executor(state.boundary, item.action, after)
    except Exception:
        outcome = repo.reconcile(state.boundary, intent)
        repo.move(
            state.history, rid, outcome, error="review_required" if outcome == "uncertain" else None
        )
        raise
    finally:
        before_publish.reset(token)
    outcome = repo.reconcile(state.boundary, intent)
    repo.move(
        state.history, rid, outcome, error="review_required" if outcome == "uncertain" else None
    )
    if outcome != "completed":
        raise HTTPException(409, "File outcome requires review")
