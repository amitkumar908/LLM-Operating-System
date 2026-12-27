"""Bounded local filesystem access with pinned root and opened-file identity checks."""
import ctypes
import os
import stat
from itertools import islice
from pathlib import Path, PureWindowsPath

if os.name == "nt":
    import msvcrt
    from ctypes import wintypes

    class _FileBasicInfo(ctypes.Structure):
        _fields_ = [("created", ctypes.c_longlong), ("accessed", ctypes.c_longlong),
                    ("written", ctypes.c_longlong), ("changed", ctypes.c_longlong),
                    ("attributes", wintypes.DWORD)]

    _kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    _open_file = _kernel.CreateFileW
    _open_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                           wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    _open_file.restype = wintypes.HANDLE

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


def open_for_observation(target, track):
    """On Windows, unflushed writes can delay timestamps. Only reuse with writers excluded."""
    if not track or os.name != "nt":
        return target.open("rb"), track
    # GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING
    handle = _open_file(str(target), 0x80000000, 1, None, 3, 0, None)
    if handle == wintypes.HANDLE(-1).value:
        if ctypes.get_last_error() == 32:  # Sharing violation: perform the ordinary authorized read.
            return target.open("rb"), False
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except OSError:
        _kernel.CloseHandle(wintypes.HANDLE(handle))
        raise
    return os.fdopen(fd, "rb"), True


def read_version(stream, info):
    """Identify a content revision on the already-authorized open handle."""
    change = info.st_ctime_ns
    if os.name == "nt":
        basic = _FileBasicInfo()
        handle = wintypes.HANDLE(msvcrt.get_osfhandle(stream.fileno()))
        if not _kernel.GetFileInformationByHandleEx(handle, 0, ctypes.byref(basic), ctypes.sizeof(basic)):
            return None
        change = basic.changed
    if not info.st_ino or not change:
        return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, change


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

    def read(self, value, limit, *, truncate=False, observed=None, complete_limit=0):
        target = self.path(value)
        before = checked_stat(target)
        if not stat.S_ISREG(before.st_mode):
            raise FileNotFoundError()
        stream, track = open_for_observation(target, observed is not None)
        with stream as source:
            self.check_handle(source, target)
            opened = os.fstat(source.fileno())
            if not os.path.samestat(before, opened) or opened.st_nlink != 1:
                raise PermissionError("File identity changed")
            self.path(value)
            # An open handle rechecks OS read access even when a prior observation is usable.
            key = self, target
            version = read_version(source, opened) if track else None
            reused = version is not None and observed.get(key) == version
            data = None if reused else source.read(limit + 1)
            self.path(value)
            if not os.path.samestat(opened, checked_stat(target)):
                raise PermissionError("File identity changed")
            if observed is not None:
                after = read_version(source, os.fstat(source.fileno()))
                if version is None or after != version:
                    observed.pop(key, None)
                    if reused:
                        raise ValueError("File changed during observation validation")
                elif data is not None and len(data) <= min(limit, complete_limit):
                    observed[key] = version
                elif not reused:
                    observed.pop(key, None)
        if reused:
            return None
        if len(data) > limit and not truncate:
            raise ValueError("File exceeds processing limit")
        return data

    def browse_entries(self, value, budget):
        """Enumerate inert metadata only, under a pinned and rechecked directory."""
        target = self.path(value)
        identity = checked_stat(target)
        visible = []
        examined = 0
        with os.scandir(target) as children:
            for child in islice(children, budget + 1):
                examined += 1
                if examined > budget:
                    break
                try:
                    check_name(child.name)
                    member = target / child.name
                    visible.append((member, checked_stat(member)))
                except (OSError, ValueError):
                    continue
        if not os.path.samestat(identity, checked_stat(self.path(value))):
            raise PermissionError("Directory identity changed")
        return visible, min(examined, budget), examined > budget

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
