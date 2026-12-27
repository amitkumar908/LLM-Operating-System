"""Run the frozen final holdout through the unchanged Phase 6.1 scorer."""

import argparse
import asyncio
import hashlib
import json
import runpy
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1]
FROZEN = "93b3101d97861ac3eb6df71c0d6dccccffb12b456ec4663942255e91dd70da7b"

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    fixture = HERE / "fixtures" / "confirmation.json"
    if args.output.resolve().is_relative_to(fixture.parent):
        parser.error("Choose an output path outside the frozen fixture directory")
    raw = fixture.read_bytes().replace(b"\r\n", b"\n")
    digest = hashlib.sha256(raw).hexdigest()
    if digest != FROZEN:
        raise ValueError("Frozen confirmation corpus changed")
    corpus = json.loads(raw)
    assert len(corpus["questions"]) == len({q["id"] for q in corpus["questions"]}) == 27
    sys.path[:0] = [str(BACKEND), str(BACKEND / "tests"), str(BACKEND / "evals")]
    with tempfile.TemporaryDirectory(prefix="p6-final-") as directory:
        root = Path(directory)
        runpy.run_path(str(BACKEND / "tests/smoke/verify_phase3.py"))["isolate"](
            root / "profile", False
        )
        measure = runpy.run_path(str(HERE.parent / "p61/evaluate.py"))["measure"]
        result = asyncio.run(measure(root, corpus, False))
    result["corpus_sha256"] = digest
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(result["metrics"], result["categories"])
