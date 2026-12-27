"""A restartable, app-created synthetic workspace under the OS temporary directory."""

import json
import tempfile
from pathlib import Path
from uuid import UUID

from nanobot.permissions.workspace import Workspace, checked_stat


def open_sandbox(identifier):
    root = Path(tempfile.gettempdir()).absolute() / "llmos-rehearsals"
    for parent in reversed(root.parents):
        checked_stat(parent)
    root.mkdir(mode=0o700, exist_ok=True)
    checked_stat(root)
    base = root / str(UUID(str(identifier)))
    docs = base / "synthetic"
    marker = base / "identity.json"
    try:
        base.mkdir(mode=0o700)
    except FileExistsError:
        checked_stat(base)
        if checked_stat(marker).st_nlink != 1 or marker.stat().st_size > 128:
            raise PermissionError("Invalid rehearsal marker")
        ws = Workspace(docs)
        ws.pin()
        if json.loads(marker.read_bytes()) != [ws.identity.st_dev, ws.identity.st_ino]:
            raise PermissionError("Rehearsal workspace identity changed")
    else:
        docs.mkdir(mode=0o700)
        info = checked_stat(docs)
        with marker.open("x", encoding="ascii") as file:
            json.dump([info.st_dev, info.st_ino], file)
    return docs, base / "history"
