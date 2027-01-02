"""Authenticated workspace metadata, bounded text and inert downloads."""
import codecs
import hashlib
import mimetypes
import stat
from collections import deque
from contextlib import contextmanager
from datetime import datetime
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, Response

from nanobot.permissions.policy import C, decide
from nanobot.permissions.workspace import PREVIEW, PROCESS, checked_stat

router = APIRouter()


@contextmanager
def workspace_errors():
    try:
        yield
    except PermissionError as exc:
        raise HTTPException(403, "Workspace access denied") from exc
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError) as exc:
        raise HTTPException(404, "Workspace resource unavailable") from exc
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(422, "Invalid resource or operation limit exceeded") from exc
    except OSError as exc:
        raise HTTPException(503, "Workspace temporarily unavailable") from exc


def entry(root, path, info):
    directory = stat.S_ISDIR(info.st_mode)
    return {"type": "directory" if directory else "file", "name": path.name,
            "path": path.relative_to(root).as_posix(), "size": None if directory else info.st_size,
            "modified": datetime.fromtimestamp(info.st_mtime).isoformat(),
            "mime": None if directory else mimetypes.guess_type(path.name)[0], "children": None}


TEXT_EXTENSIONS = {".txt", ".md", ".json", ".yaml", ".yml", ".toml", ".log", ".ts", ".tsx",
                   ".js", ".jsx", ".py", ".sh", ".html", ".css", ".cfg", ".ini"}
BROWSE_BUDGET = 2048
DIRECTORY_BUDGET = 64


def browser_entry(root, path, info, indexed):
    from nanobot.session.storage import path_key

    row = entry(root, path, info)
    suffix = path.suffix.lower()
    regular = row["type"] == "file"
    return {**row, "extension": suffix if regular else "",
            "previewable": regular and (suffix in TEXT_EXTENSIONS or (row["mime"] or "").startswith("text/")),
            "eligible": regular and suffix in {".md", ".txt"} and info.st_size <= PROCESS,
            "indexed": path_key(row["path"]) in indexed}


def browse(state, path, page_size, offset, term, recursive, order, descending, kind):
    workspace = state.boundary
    target = workspace.path(path)
    with state.history.tx() as db:
        indexed = {row[0] for row in db.execute("SELECT path_key FROM document")}
    info = checked_stat(target)
    if stat.S_ISREG(info.st_mode):
        return browser_entry(workspace.root, target, info, indexed)
    pending = deque([path])
    rows = []
    limited = False
    examined = visited = 0
    needle = term.strip().casefold()
    while pending and visited < DIRECTORY_BUDGET and examined < BROWSE_BUDGET:
        folder = pending.popleft()
        visited += 1
        try:
            members, consumed, overflow = workspace.browse_entries(folder, BROWSE_BUDGET - examined)
        except (OSError, ValueError):
            if visited == 1:
                raise
            limited = True
            continue
        examined += consumed
        limited |= overflow
        if not needle and order == "name" and kind == "all":
            # Within a single folder the shared path prefix cannot affect name order.
            members.sort(key=lambda item: (item[0].name.casefold(), item[0].name), reverse=descending)
            entries = [browser_entry(workspace.root, member, info, indexed)
                       for member, info in members[offset:offset + page_size]]
            workspace.path(path)
            return {"type": "directory", "path": target.relative_to(workspace.root).as_posix(),
                    "entries": entries, "total": len(members), "limited": limited}
        for member, metadata in members:
            directory = stat.S_ISDIR(metadata.st_mode)
            if recursive and needle and directory:
                pending.append(member.relative_to(workspace.root).as_posix())
            if needle and needle not in member.name.casefold():
                continue
            row = browser_entry(workspace.root, member, metadata, indexed)
            if ((kind == "folders" and not directory) or
                (kind == "documents" and member.suffix.lower() not in {".txt", ".md"}) or
                (kind == "documents" and directory) or
                (kind == "indexed" and not row["indexed"]) or
                (kind == "unindexed" and (not row["eligible"] or row["indexed"]))):
                continue
            rows.append(row)
    def sort_value(row):
        if order == "match":
            name = row["name"].casefold()
            return (name != needle, not name.startswith(needle), name)
        if order == "type":
            return (row["type"], row["extension"])
        if order == "size":
            return -1 if row["size"] is None else row["size"]
        return (row["name"] if order == "name" else row["modified"]).casefold()

    workspace.path(path)
    rows.sort(key=lambda row: (sort_value(row), row["path"].casefold(), row["path"]), reverse=descending)
    return {"type": "directory", "path": target.relative_to(workspace.root).as_posix(),
            "entries": rows[offset:offset + page_size], "total": len(rows), "limited": limited or bool(pending)}


@router.get("/workspace/files")
def list_workspace_files(
    request: Request, path: str = "", page_size: int | None = Query(None, ge=1, le=100),
    offset: int = Query(0, ge=0, le=BROWSE_BUDGET), term: str = Query("", max_length=200),
    recursive: bool = False, order: Literal["name", "type", "size", "modified"] = "name",
    descending: bool = False, kind: Literal["all", "folders", "documents", "indexed", "unindexed"] = "all",
):
    state = request.app.state
    workspace = state.boundary
    with workspace_errors(), state.audit.operation(C.FILE_LIST, decide(C.FILE_LIST)):
        if page_size is not None:
            from nanobot.api.security import require_owner

            require_owner(request)
            return browse(state, path, page_size, offset, term, recursive, order, descending, kind)
        target = workspace.path(path)
        info = checked_stat(target)
        if stat.S_ISREG(info.st_mode):
            return entry(workspace.root, target, info)
        return {"type": "directory", "path": target.relative_to(workspace.root).as_posix(),
                "entries": [entry(workspace.root, p, i) for p, i in workspace.entries(path)]}


@router.get("/workspace/files/read")
def read_workspace_file(request: Request, path: str, download: bool = False,
                        preview: bool = False, reference: str | None = Query(None, max_length=180)):
    state = request.app.state
    with workspace_errors(), state.audit.operation(C.FILE_READ, decide(C.FILE_READ)):
        target = state.boundary.path(path)
        mime = mimetypes.guess_type(target.name)[0] or ""
        if preview:
            from nanobot.api.security import require_owner
            from nanobot.session import retrieval

            require_owner(request)
            if target.suffix.lower() not in TEXT_EXTENSIONS and not mime.startswith("text/"):
                raise HTTPException(415, "No safe text preview for this format")
            hit = None
            if reference:
                with state.history.tx() as db:
                    try:
                        hit = retrieval.citation_row(db, reference)
                    except KeyError as exc:
                        raise HTTPException(409, "Source version unavailable") from exc
                if not hit or target != state.boundary.path(hit["path"]):
                    raise HTTPException(409, "Source version unavailable")
            limit = PROCESS if hit else 65536
            data = state.boundary.read(path, limit, truncate=True)
            if hit and hashlib.sha256(data).hexdigest() != hit["version"]:
                raise HTTPException(409, "Source version unavailable")
            if b"\x00" in data[:limit]:
                raise HTTPException(415, "Binary content has no text preview")
            short = len(data) > limit
            try:
                text = codecs.getincrementaldecoder("utf-8-sig")().decode(data[:limit], final=not short)
            except UnicodeDecodeError as exc:
                raise HTTPException(415, "Preview requires UTF-8 text") from exc
            lines = text.splitlines()
            start = max(0, hit["start_line"] - 25) if hit else 0
            return {"text": "\n".join(lines[start:start + 400]), "first_line": start + 1,
                    "truncated": short or start > 0 or len(lines) > start + 400,
                    "highlight": [hit["start_line"], hit["end_line"]] if hit else None}
        if download or not (mime.startswith("text/") or target.suffix.lower() in
                            {".md", ".json", ".yaml", ".yml", ".toml", ".log", ".ts", ".tsx", ".js"}):
            data = state.boundary.read(path, PROCESS)
            return Response(data, media_type="application/octet-stream",
                            headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(target.name)})
        data = state.boundary.read(path, PREVIEW, truncate=True)
        return PlainTextResponse(data[:PREVIEW].decode("utf-8", errors="replace")
                                 + ("\n… (truncated)" if len(data) > PREVIEW else ""))
