"""Build the bounded candidate from the archived experiment in a disposable local copy."""

import runpy
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = HERE.with_name("phase-9.02")
DEST = ROOT / ".dist/phase-9.03"
API = DEST / "llm-os/nanobot/api"


def substitute(path, old, new):
    source = path.read_text(encoding="utf8")
    if source.count(old) != 1:
        raise ValueError(f"Unexpected starting source in {path.name}")
    path.write_text(source.replace(old, new), encoding="utf8")


def build():
    source = runpy.run_path(str(OLD / "prepare_trial.py"))["materialize"]()
    if DEST.exists():
        raise FileExistsError(f"Candidate directory already exists: {DEST}")
    shutil.copytree(source, DEST)
    shutil.copyfile(HERE / "transaction.py", API / "transaction.py")
    actions = API / "actions.py"
    text = actions.read_text(encoding="utf8")
    start = text.index("            with reversible.guard")
    end = text.index('        return {"status": "applied"}', start)
    actions.write_text(
        text[:start]
        + """            def publish(ws, action, text):
                from nanobot.api.transaction import transact
                path = ws.path(action.target)
                device, inode, modified, before = item.snapshot[0]
                expected = device, inode, len(before), modified, hashlib.sha256(before).digest()
                rec = s.undo.require(s, action) if op == "restore" else None

                def validate(stage):
                    if stage == "after_commit":
                        return
                    require_owner(request)
                    ws.path(action.target)
                    if (item.workspace is not s.boundary or monotonic() >= item.expires or
                            rec and (monotonic() >= rec.expiry or s.undo.records.get(rec.run) is not rec)):
                        raise HTTPException(409, "Restoration authority expired or changed")

                try:
                    transact(path, expected, text.encode(), validate, lambda f: ws.check_handle(f, path))
                except (OSError, ValueError) as exc:
                    raise HTTPException(409, "File unavailable for protected publication") from exc

            executor = publish if op == "restore" or reserved else apply_file
            file_runs.apply(s, run, item, after, executor, revalidate)
            s.undo.forget_path(item.action.target)
            if reserved:
                target = s.boundary.path(item.action.target)
                with target.open("rb") as stream:
                    s.boundary.check_handle(stream, target)
                    info = os.fstat(stream.fileno())
                    if ((info.st_dev, info.st_ino) == item.snapshot[0][:2] and info.st_nlink == 1 and
                            hashlib.sha256(stream.read(ACTION_LIMIT+1)).digest() == reserved.edited_hash):
                        s.undo.records[run] = replace(reserved, identity=reversible.revision(info))
"""
        + text[end:],
        encoding="utf8",
    )
    store = API.parent / "session/run_store.py"
    substitute(
        store,
        '        if row["operation"] == "rename":',
        """        if row["operation"] == "restore":
            identity = boundary.path(target).stat()
            if (str(identity.st_dev), str(identity.st_ino)) != (row["device"], row["inode"]):
                return "uncertain"
        if row["operation"] == "rename":""",
    )
    substitute(actions, "contextmanager, nullcontext", "contextmanager")


if __name__ == "__main__":
    build()
