"""Authenticated workspace metadata, bounded text and inert downloads."""
import mimetypes
import stat
from contextlib import contextmanager
from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request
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


@router.get("/workspace/files")
def list_workspace_files(request: Request, path: str = ""):
    state = request.app.state
    workspace = state.boundary
    with workspace_errors(), state.audit.operation(C.FILE_LIST, decide(C.FILE_LIST)):
        target = workspace.path(path)
        info = checked_stat(target)
        if stat.S_ISREG(info.st_mode):
            return entry(workspace.root, target, info)
        return {"type": "directory", "path": target.relative_to(workspace.root).as_posix(),
                "entries": [entry(workspace.root, p, i) for p, i in workspace.entries(path)]}


@router.get("/workspace/files/read")
def read_workspace_file(request: Request, path: str, download: bool = False):
    state = request.app.state
    with workspace_errors(), state.audit.operation(C.FILE_READ, decide(C.FILE_READ)):
        target = state.boundary.path(path)
        mime = mimetypes.guess_type(target.name)[0] or ""
        if download or not (mime.startswith("text/") or target.suffix.lower() in
                            {".md", ".json", ".yaml", ".yml", ".toml", ".log", ".ts", ".tsx", ".js"}):
            data = state.boundary.read(path, PROCESS)
            return Response(data, media_type="application/octet-stream",
                            headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(target.name)})
        data = state.boundary.read(path, PREVIEW, truncate=True)
        return PlainTextResponse(data[:PREVIEW].decode("utf-8", errors="replace")
                                 + ("\n… (truncated)" if len(data) > PREVIEW else ""))
