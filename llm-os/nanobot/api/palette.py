"""Bounded search projections from the existing owner's workspace services."""

from time import monotonic
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from nanobot.api.library import storage
from nanobot.api.owner_history import history_page
from nanobot.api.security import require_owner
from nanobot.api.workspace import browse
from nanobot.permissions.policy import C, decide
from nanobot.session import memory_manager, retrieval
from nanobot.session.storage import SECRET

router = APIRouter()
LIMIT = 6


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid")
    term: str = Field("", max_length=128)
    scope: Literal["All", "Files", "Documents", "Conversations", "Memory", "Tasks", "Approvals"] = (
        "All"
    )
    conversation: str = Field("", max_length=128)


@router.post("/library/palette-search")
def search(body: Search, request: Request):
    state = request.app.state
    term = body.term.strip()
    rows = []
    limited = False

    def includes(group):
        return body.scope in ("All", group)

    def add(group, identifier, title, description="", **fields):
        if not any(
            SECRET.search(value)
            for value in [title, description, *fields.values()]
            if isinstance(value, str)
        ):
            rows.append(
                dict(group=group, id=identifier, title=title, description=description, **fields)
            )

    with storage(request) as store:
        if SECRET.search(term):
            return {"items": [], "limited": False}
        if includes("Files"):
            with state.audit.operation(C.FILE_LIST, decide(C.FILE_LIST)):
                page = browse(
                    state, "", LIMIT if term else 20, 0, term, bool(term), "match", False, "all"
                )
            limited |= page["limited"] or page["total"] > len(page["entries"])
            for file in page["entries"]:
                path = file["path"]
                add(
                    "Files",
                    path,
                    file["name"],
                    path if "/" in path else "",
                    directory=file["type"] == "directory",
                )
        if term and includes("Documents"):
            with state.audit.operation(C.FILE_READ, decide(C.FILE_READ)):
                hits = retrieval.search(store, term, LIMIT)
            for hit in hits:
                add(
                    "Documents",
                    hit["citation"],
                    hit["path"],
                    f"Lines {hit['start_line']}–{hit['end_line']}",
                    path=hit["path"],
                )
        if term and includes("Conversations"):
            with store.tx() as db:
                db.create_function("folded", 1, str.casefold, deterministic=True)
                chats = db.execute(
                    "SELECT id,title FROM conversation WHERE id NOT GLOB '@*' "
                    "AND instr(folded(title),folded(?1)) ORDER BY folded(title)=folded(?1) DESC, "
                    "instr(folded(title),folded(?1))=1 DESC, created DESC,id LIMIT ?2",
                    (term, LIMIT),
                )
                for cid, title in chats:
                    add("Conversations", cid, title)
        if (
            term
            and includes("Memory")
            and body.conversation
            and not body.conversation.startswith("@")
        ):
            try:
                page = memory_manager.page(
                    store, body.conversation, term, None, None, None, "updated", 0, LIMIT
                )
            except KeyError:
                # A chat removed in a second view must not invalidate unrelated matches.
                page = {"total": 0, "items": []}
            limited |= page["total"] > LIMIT
            for item in page["items"]:
                if not SECRET.search(item["body"]):
                    add("Memory", item["id"], item["body"][:128], conversation=body.conversation)
        if term and includes("Tasks"):
            page = history_page(request, q=term, limit=LIMIT)
            limited |= page["more"]
            for task in page["items"]:
                add(
                    "Tasks",
                    task["id"],
                    task["target"] or task["title"] or "Task",
                    task["status"] + " · " + task["id"],
                    conversation=task["conversation"],
                )
        if term and includes("Approvals"):
            page = history_page(request, q=term, approvals=True, decision="pending", limit=LIMIT)
            limited |= page["more"]
            for task in page["items"]:
                item = state.approvals.get(task["id"])
                if not item or item.owner != request.state.owner or item.expires <= monotonic():
                    continue
                add(
                    "Approvals",
                    task["id"],
                    task["target"] or "Pending change",
                    task["operation"] or "",
                )
            count = len(page["items"])
            for rid, item in state.approvals.copy().items():
                if count >= LIMIT:
                    break
                action = item.action
                if (
                    item.owner == request.state.owner
                    and item.expires > monotonic()
                    and action.operation in ("enable", "send")
                    and term.casefold()
                    in (action.operation + " " + action.target + " " + rid).casefold()
                ):
                    add("Approvals", rid, action.target, action.operation)
                    count += 1
        require_owner(request)
    return {"items": rows, "limited": limited}
