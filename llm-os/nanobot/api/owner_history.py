"""Read models for the paired desktop. These routes cannot issue approval authority."""

from time import monotonic, time
from typing import Literal

from fastapi import APIRouter, Query, Request

from nanobot.api.library import storage
from nanobot.permissions.policy import C, decide

router = APIRouter()


@router.get("/permissions")
async def permissions(request: Request):
    state = request.app.state
    with storage(request):
        available = state.boundary.identity is not None
        capabilities = {}
        for name, capability in {
            "List files": C.FILE_LIST,
            "Read workspace files": C.FILE_READ,
            "Index documents": C.FILE_READ,
            "Create rehearsal file": C.FILE_CREATE,
            "Edit rehearsal file": C.FILE_EDIT,
            "Rename rehearsal file": C.FILE_RENAME,
            "Activate local connector": C.CONNECT,
            "Activate cloud connector": C.CONNECT,
            "Send a document to the cloud model": C.CLOUD_DOCUMENT,
            "Send external messages": C.MESSAGE_SEND,
            "Execute shell commands": C.PROCESS_EXECUTION,
            "Delete files": C.FILE_DELETE,
        }.items():
            value = decide(
                capability,
                operator=True,
                configured=state.configured,
                rehearsal=state.rehearsal,
                connected="cloud" in state.enabled,
            ).value
            if (
                capability in (C.FILE_LIST, C.FILE_READ)
                and not available
                or (name == "Activate local connector" and state.agent is None)
                or name == "Activate cloud connector"
                and not state.configured
            ):
                value = "unavailable"
            capabilities[name] = value

        now = monotonic()
        pending = []
        for rid, item in state.approvals.items():
            if item.owner != request.state.owner or item.expires <= now:
                continue
            if item.action.operation in {"enable", "send"}:
                pending.append(
                    dict(
                        id=rid,
                        operation=item.action.operation,
                        target=item.action.target,
                        expires=time() + item.expires - now,
                    )
                )
        with state.history.tx() as db:
            live_files = {
                row[0]
                for row in db.execute(
                    "SELECT id FROM run WHERE conversation='@rehearsal' AND status='awaiting_approval'"
                )
            }
        count = len(pending) + sum(
            rid in live_files and item.owner == request.state.owner and item.expires > now
            for rid, item in state.approvals.items()
        )
        return dict(capabilities=capabilities, pending=count, external=pending)


@router.get("/task-history")
def history(
    request: Request,
    approvals: bool = False,
    run_id: str = Query("", max_length=128),
    q: str = Query("", max_length=128),
    conversation: str = Query("", max_length=128),
    status: str = Query("", max_length=32),
    operation: str = Query("", max_length=16),
    decision: str = Query("", max_length=32),
    since: float | None = Query(None, ge=0, allow_inf_nan=False),
    until: float | None = Query(None, ge=0, allow_inf_nan=False),
    sort: Literal["newest", "oldest"] = "newest",
    before: int | None = Query(None, ge=1, le=2**63 - 1),
    after: int = Query(0, ge=0, le=2**63 - 1),
    limit: int = Query(25, ge=1, le=100),
):
    return history_page(request, approvals=approvals, run_id=run_id, q=q, conversation=conversation,
                        status=status, operation=operation, decision=decision, since=since, until=until,
                        sort=sort, before=before, after=after, limit=limit)


def history_page(request, *, approvals=False, run_id="", q="", conversation="", status="", operation="",
                 decision="", since=None, until=None, sort="newest", before=None, after=0, limit=25):
    # Read only summary columns. One-shot API identities and prompt bodies are private.
    where = ["r.seq > ?", "(r.conversation NOT GLOB '@*' OR r.conversation='@rehearsal')"]
    args = [after]
    if before is not None:
        where.append("r.seq < ?")
        args.append(before)
    if approvals:
        where += [
            "r.conversation='@rehearsal'",
            """(a.run IS NOT NULL OR i.run IS NOT NULL OR EXISTS
            (SELECT 1 FROM run_event WHERE run=r.id AND kind='awaiting_approval'))""",
        ]
    if status == 'active':
        where.append("r.status IN ('queued','running','cancelling','awaiting_approval')")
        status = ''
    for value, clause in (
        (run_id, "r.id=?"),
        (conversation, "COALESCE(a.origin,r.conversation)=?"),
        (status, "r.status=?"),
        (operation, "COALESCE(a.operation,i.operation)=?"),
        (decision, "decision=?"),
        (since, "r.created>=?"),
        (until, "r.created<?"),
    ):
        if value is not None and value != "":
            where.append(clause)
            args.append(value)
    if q.strip():
        where.append("""(instr(lower(r.id),lower(?)) OR instr(lower(COALESCE(c.title,'')),lower(?))
                      OR instr(lower(COALESCE(a.target,i.target,'')),lower(?)))""")
        args.extend([q.strip()] * 3)
    sql = """SELECT r.seq,r.id,r.conversation,r.status,r.created,r.deadline,r.finished,
             CASE WHEN r.error IN ('approval_expired','preview_conflict','session_replaced','interrupted',
                                   'review_required','cancelled','invalid_preview') THEN r.error END error,
             a.origin,c.title,COALESCE(a.operation,i.operation) operation,
             COALESCE(a.target,i.target) target,COALESCE(a.destination,i.destination) destination,
             CASE WHEN r.conversation!='@rehearsal' THEN NULL
                  WHEN r.error='approval_expired' OR (r.status='awaiting_approval' AND r.deadline<=(julianday('now')-2440587.5)*86400.0) THEN 'expired'
                  WHEN i.run IS NOT NULL THEN 'approved'
                  WHEN r.status='rejected' THEN 'rejected'
                  WHEN r.status='cancelled' THEN 'cancelled'
                  WHEN r.status='awaiting_approval' THEN 'pending'
                  WHEN r.error='preview_conflict' THEN 'consumed'
                  ELSE 'unavailable' END decision
             FROM run r LEFT JOIN approval_record a ON a.run=r.id
             LEFT JOIN file_intent i ON i.run=r.id LEFT JOIN conversation c
             ON c.id=COALESCE(a.origin,r.conversation) WHERE """
    with storage(request) as store, store.tx() as db:
        order = "DESC" if sort == "newest" else "ASC"
        rows = db.execute(
            sql + " AND ".join(where) + f" ORDER BY r.seq {order} LIMIT ?", [*args, limit + 1]
        ).fetchall()
        return dict(items=[dict(row) for row in rows[:limit]], more=len(rows) > limit)
