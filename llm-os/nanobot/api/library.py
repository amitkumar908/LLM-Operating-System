"""Owner-paired saved conversations and explicitly selected local documents."""

import sqlite3
from contextlib import contextmanager
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from nanobot.api.execution import MAX_INFLIGHT
from nanobot.api.security import require_owner
from nanobot.api.workspace import workspace_errors
from nanobot.permissions.policy import C, decide
from nanobot.providers.errors import InferenceError
from nanobot.session import retrieval
from nanobot.session.continuity import consolidate, saved_turn
from nanobot.session.storage import ConflictError

router = APIRouter(prefix="/library")


class Title(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class Identifier(BaseModel):
    id: str


class Conversation(Title, Identifier):
    created: float
    revision: int


class Message(BaseModel):
    id: int
    run: str
    status: str
    historical: bool
    role: str
    content: str
    tool_calls: list[dict] | None = None
    tool_call_id: str | None = None
    timestamp: str | None = None
    legacy_id: str | None = None
    name: str | None = None


class Turn(BaseModel):
    prompt: str = Field(min_length=1, max_length=16000)
    client_id: UUID | None = None
    search_query: str | None = Field(default=None, min_length=1, max_length=512)
    evidence_mode: Literal["excerpts", "select_quotes"] = "excerpts"


class Evidence(BaseModel):
    document: str
    path: str
    version: str
    id: int
    start_line: int
    end_line: int
    excerpt: str
    kind: Literal["retrieved"]
    citation: str
    score: float | None = None


class Answer(BaseModel):
    run_id: str
    conversation_id: str
    response: str
    usage: dict
    read_sources: list[str]
    evidence: list[Evidence] = Field(default_factory=list)


class Fact(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    category: Literal["fact", "project"]
    expires: float | None = None


class Revision(Fact):
    revision: int = Field(ge=1)


class Memory(Identifier):
    body: str
    category: str
    conversation: str
    provenance: str
    reviewed: bool
    created: float
    updated: float
    expires: float | None
    revision: int
    through_seq: int


class Archive(BaseModel):
    conversation: Conversation
    historical: bool
    messages: list[dict[str, Any]]
    sources: list[dict[str, Any]]
    runs: list[dict[str, Any]]
    memory: list[Memory]


class Selection(BaseModel):
    paths: list[str] = Field(max_length=32)
    rebuild: bool = False
    lines: int = Field(default=8, ge=1, le=40)
    overlap: int = Field(default=1, ge=0, le=39)


class Search(BaseModel):
    query: str = Field(min_length=1, max_length=512)
    k: int = Field(default=4, ge=1, le=10)


class IndexResult(BaseModel):
    documents: int
    changed: int
    engine: str


class Summary(BaseModel):
    updated: bool
    through_seq: int


@contextmanager
def storage(request):
    require_owner(request)
    try:
        with workspace_errors():
            yield request.app.state.history
    except KeyError as exc:
        raise HTTPException(404, "Record unavailable") from exc
    except ConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(503, "History storage unavailable") from exc
    except InferenceError as exc:
        raise HTTPException(
            exc.status, str(exc), headers={"X-Agent-Error": exc.code.value}
        ) from exc


@contextmanager
def model(request):
    state = request.app.state
    if state.configured or not state.agent or not state.runtime.routing_ready:
        raise HTTPException(503, "Select a local model for saved conversations")
    if len(state.inflight) >= MAX_INFLIGHT:
        raise HTTPException(429, "Runtime busy")
    key = uuid4().hex
    state.inflight.add(key)
    try:
        yield state.agent
    finally:
        state.inflight.discard(key)


@router.post("/conversations", status_code=201)
def create(body: Title, request: Request) -> Identifier:
    with storage(request) as store:
        return Identifier(id=store.create(body.title))


@router.get("/conversations")
def conversations(
    request: Request, after: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)
) -> list[Conversation]:
    with storage(request) as store:
        return store.conversations(after, limit)


@router.get("/conversations/{cid}")
def get(cid: str, request: Request) -> Conversation:
    with storage(request) as store:
        return store.get(cid)


@router.patch("/conversations/{cid}", status_code=204)
def rename(cid: str, body: Title, request: Request):
    with storage(request) as store:
        store.change(cid, body.title)


@router.delete("/conversations/{cid}", status_code=204)
def delete(cid: str, request: Request):
    with storage(request) as store:
        store.change(cid)


@router.get("/conversations/{cid}/export")
def export(cid: str, request: Request) -> Archive:
    with storage(request) as store:
        return store.export(cid)


@router.get("/conversations/{cid}/messages", response_model_exclude_none=True)
def messages(
    cid: str,
    request: Request,
    after: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    latest: bool = False,
) -> list[Message]:
    with storage(request) as store:
        return store.page(cid, after, limit, latest)


@router.post("/conversations/{cid}/turns")
async def turn(cid: str, body: Turn, request: Request) -> Answer:
    with storage(request) as store, model(request) as agent:
        return await saved_turn(
            store,
            agent,
            cid,
            body.prompt,
            str(body.client_id) if body.client_id else None,
            lambda: require_owner(request) is None,
            body.search_query,
            body.evidence_mode,
        )


@router.post("/conversations/{cid}/consolidate")
async def summarize(cid: str, request: Request) -> Summary:
    with storage(request) as store, model(request) as agent:
        return await consolidate(store, agent, cid, lambda: require_owner(request) is None)


@router.get("/conversations/{cid}/memory")
def memories(cid: str, request: Request) -> list[Memory]:
    with storage(request) as store:
        return store.list_memory(cid)


@router.post("/conversations/{cid}/memory", status_code=201)
def remember(cid: str, body: Fact, request: Request) -> Identifier:
    with storage(request) as store:
        return Identifier(id=store.remember(cid, body.body, body.category, body.expires))


@router.patch("/conversations/{cid}/memory/{mid}")
def review(cid: str, mid: str, body: Revision, request: Request) -> Identifier:
    with storage(request) as store:
        return Identifier(
            id=store.remember(cid, body.body, body.category, body.expires, mid, body.revision)
        )


@router.delete("/conversations/{cid}/memory/{mid}", status_code=204)
def forget(cid: str, mid: str, request: Request):
    with storage(request) as store:
        store.forget(cid, mid)


@router.post("/documents/index")
def index(body: Selection, request: Request) -> IndexResult:
    with (
        storage(request) as store,
        request.app.state.audit.operation(C.FILE_READ, decide(C.FILE_READ)),
    ):
        return retrieval.refresh(store, **body.model_dump())


@router.post("/documents/search", response_model_exclude_none=True)
def search(body: Search, request: Request) -> list[Evidence]:
    with (
        storage(request) as store,
        request.app.state.audit.operation(C.FILE_READ, decide(C.FILE_READ)),
    ):
        return retrieval.search(store, body.query, body.k)


@router.get("/documents/citation", response_model_exclude_none=True)
def citation(reference: str, request: Request) -> Evidence:
    with (
        storage(request) as store,
        request.app.state.audit.operation(C.FILE_READ, decide(C.FILE_READ)),
    ):
        return retrieval.lookup(store, reference)


@router.delete("/documents/index", status_code=204)
def remove(path: str, request: Request):
    with storage(request) as store:
        retrieval.remove(store, path)


@router.delete("/history", status_code=204)
def clear(request: Request):
    with storage(request) as store:
        store.clear()
