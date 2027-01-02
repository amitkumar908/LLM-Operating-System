"""Recompute paired effects, asset totals and source identities from the retained receipts."""

import gzip
import hashlib
import json
import random
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.with_name("phase-8.01"))]
from bench import stats
from replay import ROOT, save


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf8"))


def main():
    arms = ("baseline", "candidate")
    summary = {"assets": {}, "series": []}
    rng = random.Random(803)
    for arm in arms:
        manifest = read(arm + "-bundle.json")
        assets = manifest["chunks"]
        js = [a for a in assets if a["file"].endswith(".js")]
        entry = next(a for a in js if a["entry"])

        def compressed(asset, arm=arm):
            raw = (ROOT / ".dist/phase-8.03" / arm / asset["file"]).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == asset["sha256"]
            return len(gzip.compress(raw, compresslevel=9, mtime=0))

        css = [a for a in assets if a["file"].endswith(".css")]
        summary["assets"][arm] = {
            "entry_raw": entry["bytes"],
            "entry_gzip": compressed(entry),
            "css_raw": sum(a["bytes"] for a in css),
            "css_gzip": sum(map(compressed, css)),
            "js_files": len(js),
            "css_files": len(css),
            "total_js": sum(a["bytes"] for a in js),
            "total_js_gzip": sum(map(compressed, js)),
            "entry_contributions": entry["groups"],
        }
    for series in (1, 2):
        rows = read(f"files-compare-{series}.json")["rows"]
        by_arm = {
            arm: sorted([r for r in rows if r["arm"] == arm], key=lambda r: r["pair"])
            for arm in arms
        }
        assert all(len(v) == 20 for v in by_arm.values())
        for r in rows:
            assert not r["files_api_before_open"] and r["first"]["list_requests"] == 1
            assert r["first"]["chunk_requests"] >= 1
            if r["arm"] == "candidate":
                assert "fallback_ms" not in r["first"], (
                    "Files suspended the shared desktop"
                )
            assert all(
                r[k]["list_requests"] == r[k]["chunk_requests"] == 0
                for k in ("second", "repeat")
            )
        effects = {}
        for stage in ("first", "second", "repeat"):
            for metric in (
                "controls_ms",
                "row_ms",
                "frame_ms",
                "driver_controls_ms",
                "TaskDuration_ms",
                "ScriptDuration_ms",
                "LayoutDuration_ms",
            ):
                b, c = ([r[stage][metric] for r in by_arm[arm]] for arm in arms)
                delta = [y - x for x, y in zip(b, c, strict=True)]
                bootstrap = sorted(
                    statistics.median(rng.choices(delta, k=len(delta)))
                    for _ in range(4000)
                )
                effects[stage + "_" + metric] = {
                    "baseline": stats(b),
                    "candidate": stats(c),
                    "difference_of_medians": round(
                        statistics.median(c) - statistics.median(b), 3
                    ),
                    "percent": round(
                        (statistics.median(c) / statistics.median(b) - 1) * 100, 2
                    ),
                    "paired_median": stats(delta)["median"],
                    "paired_bootstrap_95": [
                        round(bootstrap[99], 3),
                        round(bootstrap[3899], 3),
                    ],
                }
        for key in ("fcp_ms", "assets_before_files", "requests_before_files"):
            effects[key] = {arm: stats([r[key] for r in by_arm[arm]]) for arm in arms}
        summary["series"].append(effects)
        assert effects["first_row_ms"]["paired_bootstrap_95"][1] < 0, (
            "The paired series did not resolve an improvement in first usable row time"
        )
    save("comparison.json", summary)


if __name__ == "__main__":
    main()
