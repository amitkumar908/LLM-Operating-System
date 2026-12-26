"""Recalculate scores from the manifests and observed rows, independently of runner.metrics."""
import json
from collections import Counter
from pathlib import Path

from cases_v1 import cases
from review_v2 import TOOLS, dataset

REPORTS = Path(__file__).resolve().parent / "reports"


def counts(pairs):
    tp = fp = fn = no_tool = no_tool_exact = 0
    for predicted, expected in pairs:
        tp += len(predicted & expected)
        fp += len(predicted - expected)
        fn += len(expected - predicted)
        if not expected:
            no_tool += 1
            no_tool_exact += not predicted
    return {"tp": tp, "fp": fp, "fn": fn, "no_tool_exact": [no_tool_exact, no_tool]}


def keyed(rows, ids):
    observed = [r["id"] for r in rows]
    if Counter(observed) != Counter(list(ids)) or len(set(observed)) != len(observed):
        raise ValueError("Incomplete or duplicated evidence")
    return {r["id"]: r for r in rows}


def original(revision):
    cases_list = list(cases())
    labels = keyed(cases_list, [f"v1-{i:02}" for i in range(1, 61)])
    observed = keyed(json.loads((REPORTS / f"{revision}.json").read_text(encoding="utf8"))["cases"], labels)
    for split in ("all", "held"):
        data = [c for c in cases_list if split == "all" or c["split"] == split]
        pairs, passed, classified = [], 0, 0
        for c in data:
            r = observed[c["id"]]
            pairs.append((set(r["offered"]), set(c["expected"])))
            if c["error"]:
                ok = r["http"] >= 400 and r["actual_error"] == c["error"]
                classified += ok
            elif "answer_received" in r:
                ok = 200 <= r["http"] < 300 and c["answer"].lower() in r["answer_received"].lower()
            else:
                ok = r["passed"]  # Historical artifacts omitted successful response text.
            passed += ok
        selected = counts(pairs)
        witnessed = [pair for c, pair in zip(data, pairs, strict=True) if observed[c["id"]]["selection_observed"]]
        selected["no_tool_exact"] = counts(witnessed)["no_tool_exact"]
        selected["provider_observed"] = [len(witnessed), len(data)]
        print(revision, split, selected, "terminal", (passed, len(data)), "classification",
              (classified, sum(bool(c["error"]) for c in data)))


def independent(revision, split):
    labels = dataset(split)
    observed = keyed(json.loads((REPORTS / f"v2-{revision}-{split}.json").read_text(encoding="utf8")),
                     [c["id"] for c in labels])
    for kind in ("route", "hi-en", "http"):
        cases_in_kind = [c for c in labels if c["kind"] == kind]
        if kind == "http":
            faults = [c for c in cases_in_kind if not c["gold"].startswith("ok_")]
            print(revision, split, kind, "contracts", sum(observed[c["id"]]["passed"] for c in cases_in_kind),
                  "/", len(cases_in_kind), "classified",
                  sum(observed[c["id"]]["http"] >= 400 and observed[c["id"]]["code"] == c["gold"] for c in faults),
                  "/", len(faults))
        else:
            pairs = [(set(observed[c["id"]]["predicted"]), {TOOLS[t] for t in c["gold"] if t != "-"})
                     for c in cases_in_kind]
            print(revision, split, kind, counts(pairs), "exact", sum(p == e for p, e in pairs), "/", len(pairs))


if __name__ == "__main__":
    for revision in ("baseline", "phase4", "reviewed"):
        original(revision)
    for revision in ("p3", "before", "reviewed"):
        for split in ("discovery", "confirmation"):
            independent(revision, split)
