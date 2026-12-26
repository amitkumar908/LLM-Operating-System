"""Bounded local filesystem access with pinned root and opened-file identity checks."""
import ctypes
import os
import stat
from itertools import islice
from pathlib import Path, PureWindowsPath

PREVIEW = 1_048_576
PROCESS = 512_000
LIST_LIMIT = 256
OUTPUT = 128_000
PRIVATE = {"credentials", "credentials.json", "config.json", "secrets", "tokens", "tokens.json",
           "sessions", "memory", "cron", "auth.json", "oauth.json", "passwords.txt", "login data",
           "id_rsa", "id_ed25519", "appdata", "ntuser.dat", "desktop.ini", "__pycache__", "node_modules"}
PRIVATE_SUFFIX = {".key", ".pem", ".pfx", ".p12", ".kdbx", ".db", ".sqlite", ".sqlite3"}


def check_name(part):
    name = part.casefold()
    if (not part or name.startswith(".") or name.startswith(("credential", "secret", "token.", "id_"))
            or name in PRIVATE or Path(name).suffix in PRIVATE_SUFFIX or part.endswith((" ", "."))
            or PureWindowsPath(part).is_reserved() or any(ord(c) < 32 or c in ':*?"<>|~' for c in part)):
        raise PermissionError("Restricted workspace resource")


def checked_stat(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise PermissionError("Linked workspace resources are restricted")
    if not stat.S_ISDIR(info.st_mode) and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
        raise PermissionError("Restricted workspace resource")
    return info


class Workspace:
    def __init__(self, root):
        self.root = Path(root).absolute()
        if self.root.drive.startswith("\\\\") or self.root == Path(self.root.anchor):
            raise PermissionError("Select a local document directory")
        protected = {".ssh", ".aws", ".azure", ".gnupg", ".git", ".codex", ".kube", ".workspace-mcp", ".docker",
                     ".password-store", "credentials", "secrets", "tokens", "sessions", "memory", "cron"}
        check_name(self.root.name)
        if protected.intersection(part.casefold() for part in self.root.parts):
            raise PermissionError("Select a document directory")
        if os.name == "nt" and ctypes.windll.kernel32.GetDriveTypeW(self.root.anchor) == 4:
            raise PermissionError("Network workspaces are disabled")
        self.identity = None
        # Check ancestors before probing a descendant. A junction may lead to a share.
        for directory in (*reversed(self.root.parents), self.root):
            try:
                info = checked_stat(directory)
            except FileNotFoundError:
                return
            if not stat.S_ISDIR(info.st_mode):
                raise NotADirectoryError("Workspace requires directories")
        self.identity = info

    def pin(self):
        for ancestor in (*reversed(self.root.parents), self.root):
            checked_stat(ancestor)
        info = self.root.stat()
        if not stat.S_ISDIR(info.st_mode):
            raise NotADirectoryError()
        if self.identity is None:
            self.identity = info
        if not os.path.samestat(self.identity, info):
            raise PermissionError("Workspace identity changed")

    def path(self, value, *, missing=False):
        if self.identity is None:
            raise FileNotFoundError("Select an existing workspace")
        self.pin()
        raw = str(value).replace("\\", "/")
        if raw.startswith("//") or ".." in raw.split("/") or "\x00" in raw:
            raise PermissionError("Path outside allowed directory")
        path = Path(raw)
        if path.anchor:
            try:
                path = path.relative_to(self.root)
            except ValueError:
                raise PermissionError("Path outside allowed directory") from None
        target = self.root
        for i, part in enumerate(path.parts):
            check_name(part)
            target = target / part
            try:
                checked_stat(target)
            except FileNotFoundError:
                if not missing or i != len(path.parts) - 1:
                    raise
        return target

    def check_handle(self, stream, expected):
        if os.name == "nt":
            import msvcrt
            from ctypes import wintypes

            name = ctypes.windll.kernel32.GetFinalPathNameByHandleW
            name.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
            name.restype = wintypes.DWORD
            buffer = ctypes.create_unicode_buffer(32768)
            size = name(msvcrt.get_osfhandle(stream.fileno()), buffer, len(buffer), 0)
            if not 0 < size < len(buffer):
                raise PermissionError("Cannot verify opened file")
            final_path = Path(buffer.value.removeprefix(chr(92) * 2 + "?" + chr(92)))
            if final_path != expected:
                raise PermissionError("Opened file has a different location")

    def read(self, value, limit, *, truncate=False):
        target = self.path(value)
        before = checked_stat(target)
        if not stat.S_ISREG(before.st_mode):
            raise FileNotFoundError()
        with target.open("rb") as source:
            self.check_handle(source, target)
            opened = os.fstat(source.fileno())
            if not os.path.samestat(before, opened) or opened.st_nlink != 1:
                raise PermissionError("File identity changed")
            self.path(value)
            data = source.read(limit + 1)
            self.path(value)
            if not os.path.samestat(opened, checked_stat(target)):
                raise PermissionError("File identity changed")
        if len(data) > limit and not truncate:
            raise ValueError("File exceeds processing limit")
        return data

    def entries(self, value):
        target = self.path(value)
        identity = checked_stat(target)
        entries = []
        with os.scandir(target) as children:
            for child in islice(children, LIST_LIMIT + 1):
                if len(entries) == LIST_LIMIT:
                    raise ValueError("Directory exceeds listing limit")
                entries.append(child.name)
        visible = []
        for name in sorted(entries, key=str.casefold):
            try:
                child = self.path(target / name)
                visible.append((child, checked_stat(child)))
            except (OSError, ValueError):
                continue
        if not os.path.samestat(identity, checked_stat(self.path(value))):
            raise PermissionError("Directory identity changed")
        return visible
