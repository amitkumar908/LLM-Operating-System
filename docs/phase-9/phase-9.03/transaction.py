import ctypes
import hashlib
import msvcrt
import os
from ctypes import wintypes as w

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
ktm = ctypes.WinDLL("KtmW32", use_last_error=True)
INVALID = w.HANDLE(-1).value
READ = 0x80000000
WRITE = 0x40000000


def api(dll, name, restype, *argtypes):
    call = getattr(dll, name)
    call.argtypes = argtypes
    call.restype = restype
    return call


create = api(
    kernel,
    "CreateFileW",
    w.HANDLE,
    w.LPCWSTR,
    w.DWORD,
    w.DWORD,
    w.LPVOID,
    w.DWORD,
    w.DWORD,
    w.HANDLE,
)
create_tx = api(
    kernel,
    "CreateFileTransactedW",
    w.HANDLE,
    *create.argtypes,
    w.HANDLE,
    w.LPVOID,
    w.LPVOID,
)
new_tx = api(
    ktm,
    "CreateTransaction",
    w.HANDLE,
    w.LPVOID,
    w.LPVOID,
    w.DWORD,
    w.DWORD,
    w.DWORD,
    w.DWORD,
    w.LPWSTR,
)
commit = api(ktm, "CommitTransaction", w.BOOL, w.HANDLE)
abort = api(ktm, "RollbackTransaction", w.BOOL, w.HANDLE)
close = api(kernel, "CloseHandle", w.BOOL, w.HANDLE)
replace = api(
    kernel,
    "ReplaceFileW",
    w.BOOL,
    w.LPCWSTR,
    w.LPCWSTR,
    w.LPCWSTR,
    w.DWORD,
    w.LPVOID,
    w.LPVOID,
)
move = api(kernel, "MoveFileExW", w.BOOL, w.LPCWSTR, w.LPCWSTR, w.DWORD)


def check(value, name, invalid=0):
    if value == invalid:
        error = ctypes.WinError(ctypes.get_last_error())
        error.add_note(name)
        raise error
    return value


def handle_file(handle, flags, mode):
    try:
        fd = msvcrt.open_osfhandle(handle, flags | os.O_BINARY)
    except BaseException:
        close(handle)
        raise
    return os.fdopen(fd, mode, buffering=0)


def version(info, data):
    return (
        info.st_dev,
        info.st_ino,
        info.st_size,
        info.st_mtime_ns,
        hashlib.sha256(data).digest(),
    )


def inspect(path):
    with path.open("rb") as f:
        return version(os.fstat(f.fileno()), f.read(32769))


def transact(path, expected, original, checkpoint, verify_handle):
    """Validate and edit the very same transactional handle. No path replacement or unlock-to-write interval."""
    tx = check(new_tx(None, None, 0, 0, 0, 0, None), "CreateTransaction", INVALID)
    committed = False
    try:
        h = check(
            create_tx(
                str(path), READ | WRITE, 1, None, 3, 0x00200000, None, tx, None, None
            ),
            "CreateFileTransactedW",
            INVALID,
        )
        with handle_file(h, os.O_RDWR, "r+b") as stream:
            verify_handle(stream)
            info = os.fstat(stream.fileno())
            if (
                info.st_nlink != 1
                or info.st_file_attributes & 0x400
                or version(info, stream.read(32769)) != expected
            ):
                raise ValueError("Source conflict")
            checkpoint("validated")
            stream.seek(0)
            if stream.write(original) != len(original):
                raise OSError("Incomplete transaction write")
            stream.truncate()
            stream.seek(0)
            if stream.read(32769) != original:
                raise OSError("Transaction bytes differ")
            checkpoint("written")
        checkpoint("before_commit")
        check(commit(tx), "CommitTransaction")
        committed = True
        checkpoint("after_commit")
    finally:
        if not committed:
            abort(tx)
        check(close(tx), "CloseHandle")
