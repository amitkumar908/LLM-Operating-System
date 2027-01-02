"""Windows publication probes. All paths belong to the harness's disposable directory."""

import ctypes
import hashlib
import json
import msvcrt
import os
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from ctypes import wintypes as w
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-9.01")))
from baseline import samples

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


@contextmanager
def observe(path, share):
    h = check(create(str(path), READ, share, None, 3, 0, None), "CreateFileW", INVALID)
    with handle_file(h, os.O_RDONLY, "rb") as stream:
        yield stream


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


def transact(path, expected, original, checkpoint=lambda stage: None):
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


def child(path, kind):
    if kind == "ordinary":
        path.write_bytes(b"newer independent save")
    else:
        staging = path.with_name("editor-stage")
        try:
            staging.write_bytes(b"newer independent save")
            staging.replace(path)
        finally:
            staging.unlink(missing_ok=True)


def editor(path, kind):
    r = subprocess.run(
        [sys.executable, "-I", __file__, "editor", str(path), kind],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )
    return json.loads(r.stdout)


def error_of(fn):
    try:
        fn()
        return "ok"
    except OSError as exc:
        return {
            "winerror": exc.winerror,
            "errno": exc.errno,
            "call": getattr(exc, "__notes__", []),
        }


def experiment(root):
    target = root / "sample.md"
    stage = root / "staged"
    original = b"original"
    edited = b"edited"
    # Reproduce the exact writer operation first with FILE_SHARE_READ.
    result = {"shares": {}}
    for share in (1, 3, 5, 7):
        outcomes = {}
        for label in ("Path.replace", "MoveFileExW", "ReplaceFileW"):
            target.write_bytes(original)
            target.write_bytes(edited)
            stage.write_bytes(original)
            with observe(target, share) as guard:
                assert guard.read() == edited
                if label == "Path.replace":
                    val = error_of(lambda: stage.replace(target))
                elif label == "MoveFileExW":
                    val = error_of(
                        lambda: check(move(str(stage), str(target), 1), "MoveFileExW")
                    )
                else:
                    val = error_of(
                        lambda: check(
                            replace(str(target), str(stage), None, 0, None, None),
                            "ReplaceFileW",
                        )
                    )
            outcomes[label] = {
                "outcome": val,
                "restored": target.read_bytes() == original,
            }
            stage.unlink(missing_ok=True)
        result["shares"][share] = outcomes
    assert not result["shares"][1]["Path.replace"]["restored"]
    result["tx_cases"] = {}
    for name, text in samples().items():
        data = text.encode()
        target.write_bytes(data)
        saved = target.read_bytes()
        target.write_bytes(edited)
        expected = inspect(target)
        result["tx_cases"][name] = {
            "outcome": error_of(
                lambda expected=expected, saved=saved: transact(target, expected, saved)
            ),
            "original_bytes": len(data),
            "restored": target.read_bytes() == data,
            "edited_intact": target.read_bytes() == edited,
        }
    result["editor_controls"] = {}
    for mode in ("ordinary", "replace"):
        target.write_bytes(edited)
        with observe(target, 1):
            blocked = editor(target, mode)
        assert target.read_bytes() == edited
        assert (
            editor(target, mode) == "ok"
            and target.read_bytes() == b"newer independent save"
        )
        result["editor_controls"][mode] = {
            "while_read_guard": blocked,
            "after_close": "newer bytes verified",
        }
    if all(v["restored"] for v in result["tx_cases"].values()):
        result["tx_conflicts"] = {}
        for mode in ("ordinary", "replace"):
            for boundary in (
                "preview",
                "waiting",
                "validated",
                "written",
                "before_commit",
                "after_commit",
            ):
                target.write_bytes(edited)
                expected = inspect(target)
                attempt = None

                def try_editor(stage_name, boundary=boundary, mode=mode):
                    nonlocal attempt
                    if boundary == stage_name:
                        attempt = editor(target, mode)

                if boundary in ("preview", "waiting"):
                    try_editor(boundary)
                try:
                    transact(target, expected, original, try_editor)
                    outcome = "committed"
                except ValueError:
                    outcome = "refused"
                newer = target.read_bytes() == b"newer independent save"
                assert newer if attempt == "ok" else target.read_bytes() == original
                result["tx_conflicts"][mode + "_" + boundary] = {
                    "editor": attempt,
                    "restore": outcome,
                    "newer_won": newer,
                }
    # A staged rename preserves the parked file but an interrupted writer leaves the public name absent.
    target.write_bytes(edited)
    parked = root / "parked"
    target.rename(parked)
    result["parked_interval"] = {
        "target_exists": target.exists(),
        "parked_expected": parked.read_bytes() == edited,
    }
    parked.rename(target)
    target.unlink()
    result["files_after_cleanup"] = len(list(root.iterdir()))
    assert not result["files_after_cleanup"]
    return result


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(json.dumps(error_of(lambda: child(Path(sys.argv[2]), sys.argv[3]))))
    else:
        with tempfile.TemporaryDirectory(prefix="p903-fs-") as folder:
            result = experiment(Path(folder))
        result["temporary_root_removed"] = not Path(folder).exists()
        (HERE / "feasibility.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf8"
        )
