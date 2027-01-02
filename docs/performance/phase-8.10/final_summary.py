"""Compare the post-correction production bundle against the unchanged references."""

import json
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
FINAL = HERE / "final"
compare = runpy.run_path(str(HERE / "summarize.py"))["comparison"]


def read(folder, name):
    return json.loads((folder / (name + ".json")).read_text(encoding="utf8"))


rows = read(FINAL, "desktop")["rows"]
outputs = {}
for metric, fn in (
    ("first_files", lambda v: v["files"]["first"]["row_ms"]),
    ("repeat_files", lambda v: v["files"]["repeat"]["row_ms"]),
    ("first_citation", lambda v: v["citation"]["first"]),
    ("palette_to_files", lambda v: sum(v["palette_stages_ms"])),
    ("fcp", lambda v: v["files"]["fcp_ms"]),
):
    arms = [[fn(v) for v in rows if v["arm"] == a] for a in ("phase7", "phase8")]
    assert len(arms[0]) == len(arms[1]) == 20
    outputs[metric] = compare(*arms)
for mode, watched in (("watched", True), ("unattended", False)):
    arms = [
        [
            r["latency_ms"]
            for r in read(folder, "delivery-" + arm)
            if r["watched"] == watched
        ]
        for folder, arm in ((HERE, "original"), (FINAL, "final"))
    ]
    outputs[mode] = compare(*arms)
outputs["bundles"] = read(FINAL, "entry-bundles")
outputs["lifecycle"] = {}
for mode in ("natural", "profiled"):
    result = read(FINAL, mode)
    assert result["page_errors"] == 0 and result["shutdown"]["loop_closed"]
    assert not any(v for k, v in result["shutdown"].items() if k != "loop_closed")
    outputs["lifecycle"][mode] = [
        {
            "cycle": r["cycle"],
            **{
                k: r["natural" if mode == "natural" else "after_gc"][k]
                for k in (
                    "heap_bytes",
                    "nodes",
                    "jsEventListeners",
                    "intervals",
                    "attached",
                )
            },
        }
        for r in result["checkpoints"]
        if r["cycle"] in (0, 100, 250, 500, 1000, 1500, 2000)
    ]
assert (
    outputs["first_files"]["median_ms_saved"] > 0
    and outputs["first_citation"]["median_ms_saved"] > 0
)
assert outputs["watched"]["median_ms_saved"] > 0
(FINAL / "summary.json").write_text(
    json.dumps(outputs, indent=2) + "\n", encoding="utf8"
)
