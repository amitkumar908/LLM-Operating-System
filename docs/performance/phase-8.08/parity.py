"""Check chunk boundaries and repeat identical one-file updates with equal starting versions."""

import random
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from index_study import dense, original, private, retrieval, save, scale, stats, timed


def run(root):
    old = original("nanobot.session.retrieval", "chunks")
    new = retrieval.chunks
    rng = random.Random(80708)
    cases = ["", " ", "\r\n", "A" * 3000, "A" * 3001, "जल\r\n" * 20] + [
        "\n".join(
            rng.choice(["", "\t", "é" * 44, "界" * 1499, "X" * 3000, "b" * 3001])
            for _ in range(45)
        )
        for _ in range(40)
    ]

    def outcome(fn, *args):
        try:
            return list(fn(*args))
        except ValueError as e:
            return str(e)

    checks = 0
    for text in cases:
        for lines in (1, 3, 8, 40):
            for overlap in {0, 1 if lines > 1 else 0, lines - 1}:
                assert outcome(old, text, lines, overlap) == outcome(
                    new, text, lines, overlap
                )
                checks += 1
    store = scale.store_at(root, "timing")
    try:
        path = store.boundary.root / "survey.md"
        path.write_text(dense(1), encoding="utf8")
        store.initialize()
        retrieval.refresh(store, [path.name], lines=40)
        arms = {"original": old, "candidate": new}
        rows = {key: [] for key in arms}
        for i in range(31):
            for key in list(arms) if i % 2 else list(arms)[::-1]:
                path.write_text(dense(1), encoding="utf8")
                with patch.object(retrieval, "chunks", old):
                    retrieval.refresh(store, [path.name], lines=40)
                path.write_text(dense(2), encoding="utf8")
                with patch.object(retrieval, "chunks", arms[key]):
                    ms, data = timed(
                        lambda: retrieval.refresh(store, [path.name], lines=40)
                    )
                assert data["changed"] == 1
                if i:
                    rows[key].append(ms)
        return {
            "boundary_checks": checks,
            "same_update_ms": {
                key: {"samples": v, "summary": stats(v)} for key, v in rows.items()
            },
        }
    finally:
        store.close()


if __name__ == "__main__":
    with private() as root:
        save(HERE / "parity.json", run(root))
