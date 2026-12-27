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
from nanobot.session import memory_manager, retrieval
from nanobot.session.continuity import consolidate
from nanobot.session.storage import ConflictError

router = APIRouter(prefix="/library")


class Title(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class CreateConversation(Title):
    client_id: UUID | None = None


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
    expires: float | None = Field(default=None, allow_inf_nan=False)
    subject: str | None = Field(default=None, max_length=120)


class CreateFact(Fact):
    source_message: int | None = Field(default=None, ge=1)


class MemoryLink(BaseModel):
    destination: str = Field(min_length=1, max_length=128)
    revision: int = Field(ge=1)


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
    subject: str | None = None
    source_message: int | None = None


class Archive(BaseModel):
    conversation: Conversation
    historical: bool
    messages: list[dict[str, Any]]
    sources: list[dict[str, Any]]
    runs: list[dict[str, Any]]
    memory: list[Memory]


class PublicMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class TranscriptArchive(BaseModel):
    title: str
    historical: bool
    messages: list[PublicMessage]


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
    indexed_paths: list[str]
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
def create(body: CreateConversation, request: Request) -> Identifier:
    with storage(request) as store:
        return Identifier(id=store.create(body.title, body.client_id.hex if body.client_id else None))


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
def export(cid: str, request: Request, transcript_only: bool = False) -> Archive | TranscriptArchive:
    with storage(request) as store:
        return store.export(cid, transcript_only=transcript_only)


@router.get("/conversations/{cid}/messages", response_model_exclude_none=True)
def messages(
    cid: str,
    request: Request,
    after: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    latest: bool = False,
    before: int | None = Query(None, ge=1, le=2**63 - 1),
    run_id: str | None = Query(None, min_length=1, max_length=128),
) -> list[Message]:
    with storage(request) as store:
        return store.page(cid, after, limit, latest or before is not None, before=before, run_id=run_id)


@router.post("/conversations/{cid}/turns")
async def turn(cid: str, body: Turn, request: Request) -> Answer:
    from nanobot.api.runs import saved_wait

    with storage(request):
        return await saved_wait(cid, body, request)


@router.post("/conversations/{cid}/consolidate")
async def summarize(cid: str, request: Request) -> Summary:
    with storage(request) as store, model(request) as agent:
        return await consolidate(store, agent, cid, lambda: require_owner(request) is None)


@router.get("/conversations/{cid}/memory")
def memories(cid: str, request: Request) -> list[Memory]:
    with storage(request) as store:
        return store.list_memory(cid)


@router.post("/conversations/{cid}/memory", status_code=201)
def remember(cid: str, body: CreateFact, request: Request) -> Identifier:
    with storage(request) as store:
        return Identifier(id=store.remember(cid, body.body, body.category, body.expires, subject=body.subject, source_message=body.source_message))


@router.patch("/conversations/{cid}/memory/{mid}")
def review(cid: str, mid: str, body: Revision, request: Request) -> Identifier:
    with storage(request) as store:
        return Identifier(
            id=store.remember(cid, body.body, body.category, body.expires, mid, body.revision, subject=body.subject)
        )


@router.delete("/conversations/{cid}/memory/{mid}", status_code=204)
def forget(cid: str, mid: str, request: Request, revision: int | None = Query(None, ge=1)):
    with storage(request) as store:
        store.forget(cid, mid, revision)


@router.get("/conversations/{cid}/memory-page")
def memory_page(cid: str, request: Request, term: str = Query("", max_length=200),
                category: Literal["fact","project","summary","legacy"] | None = None,
                expiration: Literal["scheduled","permanent"] | None = None,
                origin: Literal["owned","linked"] | None = None,
                order: Literal["created","updated"] = "updated", offset: int = Query(0,ge=0,le=100000),
                limit: int = Query(20,ge=1,le=100)):
    with storage(request) as store:
        return memory_manager.page(store,cid,term,category,expiration,origin,order,offset,limit)


@router.get("/conversations/{cid}/memory-export")
def memory_export(cid: str, request: Request):
    from nanobot.session.storage import SECRET

    with storage(request) as store, store.snapshot(cid) as db:
        memory_manager.public_chat(db,cid)
        rows = store.memories(db,cid)
        return {"conversation":cid, "records":[Memory(**r) for r in rows if not any(
            SECRET.search(str(r.get(key) or "")) for key in ("body","subject","provenance"))]}


@router.post("/conversations/{cid}/memory/{mid}/link", status_code=204)
def link_memory(cid: str, mid: str, body: MemoryLink, request: Request):
    with storage(request) as store:
        memory_manager.link(store,cid,mid,body.destination,body.revision)


@router.delete("/conversations/{cid}/memory-links/{mid}", status_code=204)
def unlink_memory(cid: str, mid: str, request: Request, revision: int = Query(ge=1)):
    with storage(request) as store:
        memory_manager.unlink(store,cid,mid,revision)


@router.get("/conversations/{cid}/memory/{mid}/origin")
def memory_origin(cid: str, mid: str, request: Request):
    with storage(request) as store, store.snapshot(cid) as db:
        memory_manager.public_chat(db,cid)
        row = db.execute("SELECT m.conversation,r.id FROM "
                         "(SELECT * FROM memory WHERE " + memory_manager.VISIBLE + " AND id=?2) m "
                         "LEFT JOIN message msg ON msg.id=m.source_message "
                         "LEFT JOIN run r ON r.id=msg.run AND r.conversation=m.conversation",(cid,mid)).fetchone()
        if not row:
            raise KeyError("Memory unavailable")
        return {"conversation":row[0],"run":row[1]}


@router.get("/documents/index")
def index_count(request: Request, details: bool = False, path: str | None = Query(None, max_length=1024), offset: int = Query(0, ge=0, le=128),
                limit: int = Query(8, ge=1, le=16)):
    with (
        storage(request) as store,
        request.app.state.audit.operation(C.FILE_READ, decide(C.FILE_READ)),
    ):
        if details:
            return retrieval.index_page(store, offset, limit, path)
        with store.tx() as db:
            return {"documents": db.execute("SELECT count(*) FROM document").fetchone()[0]}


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
