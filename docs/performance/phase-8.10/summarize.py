"""Summarize retained raw observations without trimming slow results."""

import json
import math
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / (name + ".json")).read_text(encoding="utf8"))


def distribution(values):
    ordered = sorted(values)
    med = statistics.median(ordered)
    summary = {
        "n": len(values),
        "min": min(values),
        "median": med,
        "p95": ordered[math.ceil(0.95 * len(values)) - 1],
        "max": max(values),
        "MAD": statistics.median(abs(x - med) for x in values),
    }
    if len(values) >= 100:
        summary["p99"] = ordered[math.ceil(0.99 * len(values)) - 1]
    return {k: round(v, 3) for k, v in summary.items()}


def comparison(a, b):
    assert len(a) == len(b)
    old, new = map(distribution, (a, b))
    return {
        "before": old,
        "after": new,
        "median_ms_saved": round(old["median"] - new["median"], 3),
        "median_percent_saved": round(100 * (1 - new["median"] / old["median"]), 2),
        "p95_ms_saved": round(old["p95"] - new["p95"], 3),
        "candidate_faster_pairs": sum(x > y for x, y in zip(a, b, strict=True)),
    }


def summarize():
    output = {}
    desktop = load("desktop")["rows"]
    for key, select in {
        "files_first": lambda r: r["files"]["first"]["row_ms"],
        "files_repeat": lambda r: r["files"]["repeat"]["row_ms"],
        "citation_first": lambda r: r["citation"]["first"],
        "citation_repeat": lambda r: r["citation"]["repeat"],
        "palette_open": lambda r: r["citation"]["palette_first"],
        "first_palette_files": lambda r: sum(r["palette_stages_ms"]),
        "application_fcp": lambda r: r["files"]["fcp_ms"],
        "plain_fcp": lambda r: r["plain_fcp_ms"],
    }.items():
        output[key] = comparison(
            *[
                [select(r) for r in desktop if r["arm"] == a]
                for a in ("phase7", "phase8")
            ]
        )
    for k, v in load("api")["1000"].items():
        output["api_1000_series_" + k] = comparison(
            *[[r[arm] for r in v["rows"]] for arm in ("original", "candidate")]
        )
    db = load("database")["10000"]["missing"]
    for k in ("store", "api"):
        output["empty_memory_" + k] = comparison(
            *[db[a][k]["raw_ms"] for a in ("original", "current")]
        )
    output["dense_chunk"] = comparison(
        *[
            load("index")["lines_40"][a]["chunk_ms"]["samples"]
            for a in ("original", "current")
        ]
    )
    output["complete_update"] = comparison(
        *[
            load("reset")["same_update_ms"][a]["samples"]
            for a in ("original", "candidate")
        ]
    )
    output["context_46"] = comparison(
        *[
            load("context")["retained_history"]["ms"][a]["samples"]
            for a in ("original", "candidate")
        ]
    )
    if all(
        (HERE / ("delivery-" + a + ".json")).exists() for a in ("original", "final")
    ):
        for key, watched in (("watched", True), ("unattended", False)):
            arms = [
                [
                    r["latency_ms"]
                    for r in load("delivery-" + a)
                    if r["watched"] == watched
                ]
                for a in ("original", "final")
            ]
            if arms[0] and len(arms[0]) == len(arms[1]):
                output[key] = comparison(*arms)
    (HERE / "comparison.json").write_text(
        json.dumps(output, indent=2) + "\n", encoding="utf8"
    )
    return output


if __name__ == "__main__":
    for k, v in summarize().items():
        print(
            k,
            *(v[a]["median"] for a in ("before", "after")),
            *(v[a]["p95"] for a in ("before", "after")),
            v["candidate_faster_pairs"],
        )
