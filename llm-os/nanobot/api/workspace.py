"""Read-only workspace browser routes."""

import mimetypes
import os
import stat
from contextlib import contextmanager
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse

from nanobot.agent.tools.filesystem import _resolve_path

router = APIRouter()

@contextmanager
def _workspace_target(request: Request, path: str):
    root = request.app.state.workspace
    try:
        yield root, _resolve_path(str(root / path), workspace=root, allowed_dir=root)
    except PermissionError as exc:
        raise HTTPException(403, "Workspace access denied") from exc
    except (FileNotFoundError, NotADirectoryError) as exc:
        raise HTTPException(404, "Path not found") from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(400, "Invalid workspace path") from exc
    except OSError as exc:
        raise HTTPException(503, "Workspace temporarily unavailable") from exc


@router.get("/workspace/files")
def list_workspace_files(request: Request, path: str = ""):
    """Return browser paths with URL-style separators on every host."""
    with _workspace_target(request, path) as (root, target):
        info = target.stat()
        relative = target.relative_to(root).as_posix()
        if stat.S_ISREG(info.st_mode):
            return {
                "type": "file", "name": target.name, "path": relative, "size": info.st_size,
                "modified": datetime.fromtimestamp(info.st_mtime).isoformat(),
                "mime": mimetypes.guess_type(target.name)[0] or "application/octet-stream",
            }
        if not stat.S_ISDIR(info.st_mode):
            raise HTTPException(404, "Directory not found")

        entries = []
        for child in sorted(target.iterdir()):
            try:
                resolved = _resolve_path(str(child), workspace=root, allowed_dir=root)
                info = resolved.stat()
            except (OSError, RuntimeError, ValueError):
                continue
            directory = stat.S_ISDIR(info.st_mode)
            children = None
            if directory:
                try:
                    with os.scandir(resolved) as contents:
                        children = sum(1 for _ in contents)
                except OSError:
                    pass  # The directory itself is visible, but its count is unknown.
            entries.append({
                "type": "directory" if directory else "file", "name": child.name,
                "path": child.relative_to(root).as_posix(), "size": None if directory else info.st_size,
                "modified": datetime.fromtimestamp(info.st_mtime).isoformat(),
                "mime": None if directory else mimetypes.guess_type(child.name)[0], "children": children,
            })
        return {"type": "directory", "path": relative, "entries": entries}


_TEXT_EXTENSIONS = {".md", ".json", ".txt", ".py", ".yaml", ".yml", ".toml", ".sh", ".log", ".html", ".css", ".js", ".ts", ".tsx"}
_MAX_PREVIEW_CHARS = 1_048_576


@router.get("/workspace/files/read")
def read_workspace_file(request: Request, path: str, download: bool = False):
    """Read a bounded text preview or stream a file download."""
    with _workspace_target(request, path) as (_, target):
        if not stat.S_ISREG(target.stat().st_mode):
            raise HTTPException(404, "File not found")
        mime = mimetypes.guess_type(target.name)[0] or ""
        if download or not (mime.startswith("text/") or target.suffix.lower() in _TEXT_EXTENSIONS):
            return FileResponse(target, filename=target.name)
        with target.open(encoding="utf-8", errors="replace") as stream:
            content = stream.read(_MAX_PREVIEW_CHARS + 1)
        if len(content) > _MAX_PREVIEW_CHARS:
            content = content[:_MAX_PREVIEW_CHARS] + "\n\n... (truncated at 1,048,576 characters)"
        return PlainTextResponse(content)
