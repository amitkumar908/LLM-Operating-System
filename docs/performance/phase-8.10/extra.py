"""Independent edge cases and the extended, instrumented lifecycle control."""

import asyncio
import cProfile  # noqa: F401 -- load stdlib profile before historical harness paths
import runpy
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import original, private, save


def load(phase, file, name):
    folder = HERE.with_name("phase-8." + phase)
    sys.path.insert(0, str(folder))
    return runpy.run_path(str(folder / file))[name]


def edges(root):
    from copy import deepcopy

    from nanobot.agent import inference
    from nanobot.session import retrieval
    from p5_review import scale

    old = original("nanobot.session.retrieval", "chunks")
    texts = [
        " \u2028\r\n",
        "📦" * 3001,
        "अ\u0301\r" * 1501,
        "\r\n".join(["", "A" * 1499, "हिंदी", "B" * 1501, ""]),
        "\n".join(str(i) + " 🧾" * (i % 47) for i in range(151)),
    ]

    def observed(fn, *args):
        try:
            return list(fn(*args))
        except ValueError as exc:
            return type(exc).__name__, str(exc)

    count = 0
    for text in texts:
        for lines, overlap in [(1, 0), (7, 0), (7, 6), (13, 4), (17, 16)]:
            assert observed(old, text, lines, overlap) == observed(
                retrieval.chunks, text, lines, overlap
            )
            count += 1
    parity = load("09", "context_study.py", "fit_result")
    inputs = parity.__globals__["inputs"]
    old_fit = original("nanobot.agent.inference", "fit")
    fits = 0
    for n in (0, 1, 2, 9, 29):
        messages, tools = inputs(n)
        if n == 0:
            messages = []
        if n == 29:
            messages[-1]["content"] = "Do not edit. तुलना " * 2048
        for cap in (1, 127, 1024, 4095, 8192, 32768):
            a = parity(old_fit, deepcopy(messages), tools, cap)
            b = parity(inference.fit, deepcopy(messages), tools, cap)
            assert a == b
            fits += 1
    store = scale.store_at(root, "edge")
    try:
        index_edges(store, root, scale, retrieval)
    finally:
        store.close()
    return {
        "extra_chunk_parity": count,
        "extra_fit_parity": fits,
        "rollback": True,
        "change_during_read": True,
        "rename_restart_delete": True,
    }


def index_edges(store, root, scale, retrieval):
    store.initialize()
    path = store.boundary.root / "one.md"
    twin = path.with_name("two.md")
    empty = path.with_name("empty.md")
    path.write_bytes("Gauge\r\nहिंदी river\n".encode())
    twin.write_bytes(path.read_bytes())
    empty.write_bytes(b"")
    names = [p.name for p in (path, twin, empty)]
    assert retrieval.refresh(store, names)["changed"] == 3
    before = retrieval.search(store, "river", 4)
    assert len(before) == 1 and before[0]["path"] == "one.md"
    assert retrieval.refresh(store, names * 2)["changed"] == 0
    with patch.object(
        retrieval, "chunks", side_effect=RuntimeError("synthetic interruption")
    ):
        try:
            retrieval.refresh(store, names, rebuild=True)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Expected interrupted rebuild")
    assert retrieval.search(store, "river", 4) == before
    original_read = store.boundary.read

    def change_after_read(name, *args):
        data = original_read(name, *args)
        if name == path.name:
            path.write_text("New replacement evidence", encoding="utf8")
        return data

    with patch.object(store.boundary, "read", side_effect=change_after_read):
        retrieval.refresh(store, [path.name], rebuild=True)
    assert not retrieval.search(store, "river", 4)
    moved = path.with_name("moved.md")
    path.rename(moved)
    retrieval.refresh(store, [path.name, twin.name, moved.name])
    hit = retrieval.search(store, "replacement", 1)[0]
    assert retrieval.lookup(store, hit["citation"])["excerpt"] == hit["excerpt"]
    boundary = store.boundary
    store.close()
    reopened = scale.Counted(boundary, root / "history")
    try:
        reopened.initialize()
        assert retrieval.refresh(reopened, [moved.name])["changed"] == 0
        assert retrieval.search(reopened, "replacement", 1)[0] == hit
        moved.unlink()
        retrieval.refresh(reopened, [moved.name])
        assert not retrieval.search(reopened, "replacement", 1)
    finally:
        reopened.close()


if __name__ == "__main__":
    kind = sys.argv[1]
    output = HERE / "final" if sys.argv[2:] == ["final"] else HERE
    output.mkdir(exist_ok=True)
    with private() as root:
        if kind in ("natural", "profiled", "control"):
            census = (
                runpy.run_path(str(HERE / "heap_census.py"))["census"]
                if kind == "profiled"
                else None
            )
            result = load("06", "lifecycle.py", "study")(
                root, kind, 2000, output, census
            )
        elif kind == "race":
            result = load("07", "race.py", "study")(root)
        elif kind == "processes":
            result = load("06", "processes.py", "measure")(True)
        elif kind == "memory-pages":
            result = asyncio.run(load("05", "query_checks.py", "run")(root))
        elif kind == "directory":
            result = load("04", "equivalence.py", "run")(root)
        else:
            result = edges(root)
        save(output / (kind + ".json"), result)
