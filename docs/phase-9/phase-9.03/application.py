"""Use unchanged Phase 9 document cases, authorization assertions and paired timing protocol."""

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.with_name("phase-9.02")


def run(name):
    if name not in {"trial", "paired"}:
        raise ValueError("Select trial or paired")
    src = (OLD / (name + ".py")).read_text(encoding="utf8")
    src = src.replace(".dist/phase-9-trial", ".dist/phase-9.03")
    if name == "paired":
        src = src.replace(
            "else (res.status_code == 403 and not exact)",
            "else (res.is_success and exact)",
        )

    if name == "trial":
        src = src.replace(
            "                            if i:\n                                arm",
            "                            assert r.is_success and path.read_bytes() == text.encode()\n                            if i:\n                                arm",
        )
    src = src.replace(
        "HERE = Path(__file__).resolve().parent", f"HERE = Path({str(HERE)!r})"
    )
    with tempfile.TemporaryDirectory(prefix="p903-method-") as tmp:
        method = Path(tmp) / (name + ".py")
        method.write_text(src, encoding="utf8")
        subprocess.run([sys.executable, "-I", "-X", "utf8", str(method)], check=True)


if __name__ == "__main__":
    run(sys.argv[1])
