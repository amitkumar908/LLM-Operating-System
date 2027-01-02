"""Restore missing benchmark-only bundles from the pinned Git tree and verify recorded hashes."""

import hashlib
import io
import json
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PHASE = HERE.with_name("phase-8.03")


def matches(directory, arm):
    record = json.loads((PHASE / (arm + "-bundle.json")).read_text(encoding="utf8"))
    return all(
        (path := directory / x["file"]).is_file()
        and hashlib.sha256(path.read_bytes()).hexdigest() == x["sha256"]
        for x in record["chunks"]
    )


def prepare():
    with tempfile.TemporaryDirectory(prefix="phase8-reference-") as temp:
        checkout = Path(temp)
        front = checkout / "os_frontend"
        for arm in ("baseline", "candidate"):
            out = ROOT / ".dist/phase-8.03" / arm
            if matches(out, arm):
                print(arm, "matches all archived chunk hashes")
                continue
            if out.exists():
                raise RuntimeError(
                    "Existing reference differs from recorded bytes: " + arm
                )
            if not front.exists():
                archive = subprocess.check_output(
                    [
                        "git",
                        "archive",
                        "--format=zip",
                        "352747780fe7b05505c665f729536e5b795ddc22",
                        "os_frontend",
                    ],
                    cwd=ROOT,
                )
                with zipfile.ZipFile(io.BytesIO(archive)) as snapshot:
                    snapshot.extractall(checkout)
                shutil.copytree(
                    ROOT / "os_frontend/node_modules", front / "node_modules"
                )
            if arm == "candidate":
                comp = front / "src/components"
                shutil.copy2(
                    ROOT / "os_frontend/src/components/FilesOnDemand.tsx",
                    comp / "FilesOnDemand.tsx",
                )
                for basename, component in (
                    ("AppShell.tsx", "Files"),
                    ("Window.tsx", "FileViewer"),
                ):
                    path = comp / basename
                    old = (
                        f"const {component} = lazy(() => import('./apps/FileViewer'));"
                    )
                    source = path.read_text(encoding="utf8")
                    assert source.count(old) == 1
                    path.write_text(
                        source.replace(
                            old, f"import {component} from './FilesOnDemand';"
                        ),
                        encoding="utf8",
                    )
            subprocess.run(["npm.cmd", "run", "build"], cwd=front, check=True)
            assert matches(front / "dist", arm)
            shutil.copytree(front / "dist", out)


if __name__ == "__main__":
    prepare()
