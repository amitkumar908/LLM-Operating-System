"""Materialize the archived experiment without modifying production or existing scratch work."""

import io
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REF = "58e170df75b9c87d566abb72ff125f028fbf6b52"


def materialize():
    destination = ROOT / ".dist/phase-9-trial"
    with tempfile.TemporaryDirectory(prefix="p9-source-") as folder:
        src = Path(folder)
        data = subprocess.check_output(
            ["git", "archive", "--format=zip", REF], cwd=ROOT
        )
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            archive.extractall(src)
        subprocess.run(
            [
                "git",
                "apply",
                "--no-index",
                "--unidiff-zero",
                "--whitespace=error",
                str(HERE / "candidate.diff"),
            ],
            cwd=src,
            check=True,
        )
        if destination.exists():
            for p in src.rglob("*"):
                if p.is_file():
                    copy = destination / p.relative_to(src)
                    if not copy.is_file() or copy.read_bytes().replace(
                        b"\r\n", b"\n"
                    ) != p.read_bytes().replace(b"\r\n", b"\n"):
                        raise ValueError(
                            "Existing experiment copy differs: "
                            + p.relative_to(src).as_posix()
                        )
            return destination
        destination.parent.mkdir(exist_ok=True)
        shutil.copytree(src, destination)
        return destination


if __name__ == "__main__":
    materialize()
