"""Paired, workspace-scoped desktop run contracts."""

import asyncio
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from nanobot.api import owner_history
from nanobot.api.library import Turn, storage
from nanobot.providers.errors import PUBLIC, Failure
from nanobot.session import run_store as repo

router = APIRouter()
router.include_router(owner_history.router)


class Submit(BaseModel):
    client_id: UUID
    prompt: str = Field(min_length=1, max_length=16000)
    search_query: str | None = Field(default=None, min_length=1, max_length=512)
    document: str | None = Field(default=None, min_length=1, max_length=1024)
    compare_with: str | None = Field(default=None, min_length=1, max_length=1024)
    document_action: Literal["overview"] | None = None


class Status(BaseModel):
    id: str
    conversation: str
    status: Literal[
        "queued",
        "running",
        "awaiting_approval",
        "cancelling",
        "completed",
        "failed",
        "cancelled",
        "rejected",
        "interrupted",
        "uncertain",
        "imported",
    ]
    client: str | None
    created: float
    started: float | None
    finished: float | None
    deadline: float | None
    provider: str | None
    model: str | None
    error: str | None
    usage: dict
    response: str | None
    citations: list[str]
    result_state: str
    answer_status: Literal["supported","partial","conflicting","insufficient","ambiguous"] | None = None


class Event(BaseModel):
    seq: int
    run: str
    at: float
    kind: str


class Summary(BaseModel):
    created: float
    seq: int
    id: str
    status: str


def request_key(request, body_key):
    header = request.headers.get("idempotency-key")
    try:
        key = UUID(header) if header else body_key
    except ValueError:
        raise HTTPException(422, "Expected UUID idempotency key") from None
    if body_key and key != body_key:
        raise HTTPException(409, "Conflicting request identifiers")
    return str(key or uuid4())


def terminal_error(row, headers=None):
    if row["status"] == "completed":
        return
    error = row["error"] or row["status"]
    try:
        code = Failure(error)
    except ValueError:
        raise HTTPException(409, "Run " + row["status"], headers=headers) from None
    status, detail = PUBLIC[code]
    raise HTTPException(status, detail, headers={**(headers or {}), "X-Agent-Error": code.value})


@router.post("/conversations/{cid}/runs", status_code=202)
async def submit(cid: str, body: Submit, request: Request, response: Response) -> Status:
    with storage(request) as store:
        if (body.compare_with or body.document_action) and not body.document:
            raise HTTPException(422, "An explicit document is required")
        if body.document:
            from nanobot.session.retrieval import relative

            if not body.search_query:
                raise HTTPException(422, "Document selection requires a search query")
            primary = relative(body.document)
            if body.compare_with:
                from nanobot.session.storage import path_key

                if body.document_action or path_key(primary) == path_key(relative(body.compare_with)):
                    raise HTTPException(422, "Select two distinct documents for comparison")
        rid, _ = request.app.state.runs.submit(
            request,
            cid,
            request_key(request, body.client_id),
            body.model_dump(exclude={"client_id"}, exclude_none=True),
        )
        row = repo.view(store, rid)
        if row["status"] in repo.TERMINAL:
            response.status_code = 200
        response.headers["Location"] = "/runs/" + rid
        return row


@router.get("/runs/{rid}")
def status(rid: str, request: Request, conversation: str | None = Query(None, min_length=1, max_length=128)) -> Status:
    with storage(request) as store:
        return repo.view(store, rid, conversation)


@router.get("/runs/{rid}/events")
def events(
    rid: str,
    request: Request,
    after: int = Query(0, ge=0, le=2**63 - 1),
    limit: int = Query(50, ge=1, le=100),
) -> list[Event]:
    with storage(request) as store:
        return repo.events(store, rid, after, limit)


@router.get("/conversations/{cid}/runs")
def listing(
    cid: str,
    request: Request,
    client_id: UUID | None = None,
    latest: bool = False,
    before: int | None = Query(None, ge=1, le=2**63 - 1),
    after: int = Query(0, ge=0, le=2**63 - 1),
    limit: int = Query(50, ge=1, le=100),
) -> list[Summary]:
    with storage(request) as store:
        return repo.listing(store, cid, after, limit, str(client_id) if client_id else None, latest=latest, before=before)


@router.post("/runs/{rid}/cancel")
async def cancel(rid: str, request: Request) -> Status:
    with storage(request):
        return request.app.state.runs.cancel(rid)


async def saved_wait(cid, body: Turn, request):
    """Older saved-turn clients expect cancellation of their own synchronous request."""
    from nanobot.api.security import require_owner
    from nanobot.session import retrieval

    manager = request.app.state.runs
    payload = body.model_dump(exclude={"client_id"})
    if body.evidence_mode == "select_quotes" and not body.search_query:
        raise ValueError("Search query required")
    rid, created = manager.submit(request, cid, request_key(request, body.client_id), payload)
    task = manager.jobs.get(rid)
    if task:
        try:
            result = await asyncio.shield(task)
        except asyncio.CancelledError:
            if asyncio.current_task().cancelling():
                if created:
                    manager.cancel(rid)
                    await asyncio.gather(task, return_exceptions=True)
                raise
            # An operator cancelled the worker while this compatibility waiter is still connected.
            result = None
        require_owner(request)
        if result:
            return result
    row = repo.view(manager.store, rid)
    terminal_error(row)
    if row["response"] is None:
        raise HTTPException(410, "Saved reply unavailable")
    with manager.store.tx() as db:
        sources = [r[0] for r in db.execute("SELECT path FROM source WHERE run=?", (rid,))]
    return dict(
        run_id=rid,
        conversation_id=cid,
        response=row["response"],
        usage=row["usage"],
        read_sources=sources,
        evidence=[retrieval.lookup(manager.store, c) for c in row["citations"]],
    )
