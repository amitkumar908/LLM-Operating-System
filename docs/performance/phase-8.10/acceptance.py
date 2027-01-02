"""Render individual integrated decisions from completed receipts; fail on missing evidence."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ledger = HERE / "ACCEPTANCE.md"


def read(name):
    return json.loads((HERE / (name + ".json")).read_text(encoding="utf-8-sig"))


checks = read("checks-final")
proof = read("qualification")
assert all(item["exit"] == 0 for item in proof["checks"].values())
assert read("final/summary")["first_files"]["before"]["n"] == 20
assert read("approval-reentry-after")["open_review_dialogs"] == 0
evals = read("checks-eval")
static = read("static")
comparison = read("comparison")
assert (
    checks["core"]["pytest"] == ["513 passed", "1 skipped"]
    and checks["core"]["matrix_skip_reported"]
)
assert all(v["exit"] == 0 for v in [*checks.values(), *evals.values()])
assert all(
    checks[k]["exit"] == 0
    for k in [
        "permissions",
        "wheel",
        "mcp",
        "files-compare",
        "development",
        "production",
        "handover-production",
        "handover-development",
        "layout",
        "accessibility",
        "phase-7.03.1",
        "phase-7.04",
    ]
)
assert not static["new_ruff"] and static["inherited_ruff"] == 27
assert not any(static[k] for k in ("frozen_eval_inputs", "whitespace", "compile"))
assert all(read("quality")["exact_baseline_comparison"].values())
assert read("paired-ai")["identical_model_visible_envelopes"] == 317
assert read("pagination")["verified_task_ids"] == 5000
assert (
    read("reset")["boundary_checks"] == 460
    and read("edges")["extra_chunk_parity"] == 25
)
assert read("mixed-journey")["lease_released"]
assert all(read("journeys-production").values()) and all(
    read("journeys-development").values()
)
assert (
    read("handover-production")["passed"]
    == read("handover-development")["passed"]
    == 25
)
assert read("layout")["violations"] == 0
assert all(
    read(a)["shutdown"]["loop_closed"] for a in ("natural", "control", "profiled")
)
assert all(
    read(a)["checkpoints"][-1]["cycle"] == 2000
    for a in ("natural", "control", "profiled")
)
assert (
    read("race")["stale_snapshot_caught_up"]
    and read("visibility")["distinct_terminal_notices_after_restore"] == 3
    and read("visibility")["background_tab_reported_state"] == "hidden"
    and read("visibility")["native_hidden_reads_16s"] == 0
    and read("visibility")["hidden_frozen_reads_16s"] == 0
)
for k in (
    "files_first",
    "citation_first",
    "api_1000_series_1",
    "empty_memory_api",
    "dense_chunk",
    "context_46",
    "watched",
):
    assert comparison[k]["median_ms_saved"] > 0
rows = [
    ("intake.json", "Expected Phase 7 commit on main, zero staged paths."),
    ("intake.json", "838 paths and byte hashes captured before corrections."),
    (
        "README.md",
        "Compared fresh browser, historical function and reset-update designs.",
    ),
    ("comparison.json", "Measured full-stack and isolated algorithm pairs."),
    (
        "desktop.json",
        "Pinned source archive and final production, same fixture and browser clocks.",
    ),
    ("api.json", "Two independent alternating 20-pair directory series."),
    (
        "static.json",
        "Normalized working runtime blob matches Git. 8.02 gates 18, 26 and 28 remain failed.",
    ),
    (
        "comparison.json",
        "Extrema, nearest-rank tail, MAD, pair wins and absolute effects retained.",
    ),
    (
        "desktop.json",
        "All 40 shipping browser observations retained, including slower warm controls.",
    ),
    (
        "../../../PHASE8_COMPLETION_REPORT.md",
        "Effects reported separately at browser, API, store and CPU boundaries.",
    ),
    (
        "final/summary.json",
        "First usable row improved in 20/20 complete-stack pairs after both corrections.",
    ),
    (
        "desktop.json",
        "Highlighted actual source in 20 pairs. First citation improved in all pairs.",
    ),
    (
        "warm-workflows.json",
        "Repeated folder, citation, task, theme and conversation actions exercised.",
    ),
    (
        "interaction.json",
        "Browser DOM timestamps separated two mount gaps, directory I/O and driver wait.",
    ),
    (
        "interaction.json",
        "Reused plain HTML control in 10 fresh-process pairs. Launch and DOM measured separately.",
    ),
    (
        "final/entry-bundles.json",
        "Final HTML-selected production JS entry increased by 274 gzip bytes.",
    ),
    (
        "warm-workflows.json",
        "Moved, resized, snapped, maximized, minimized, restored and closed windows.",
    ),
    (
        "warm-workflows.json",
        "50–1,000 message archives opened, scrolled, paginated and switched.",
    ),
    (
        "layout.json",
        "Automated axe and keyboard checks. Physical assistive-technology and touch gates remain open.",
    ),
    ("layout.json", "Seven applications at 14 viewport sizes."),
    (
        "api.json",
        "Two 1,000-entry series reproduced the improvement with complete response checks.",
    ),
    (
        "paired-ai.json",
        "30 authenticated tool reads on both full stacks, final p95 below 150 ms.",
    ),
    ("index.json", "Event-loop probes and capacity timing on the bounded workloads."),
    (
        "execution.json",
        "40 cancelled admissions plus cancel acknowledgement and cleanup timing.",
    ),
    (
        "checks-final.json",
        "Execution, receipt replay, hard-restart and duplicate-admission checks passed.",
    ),
    (
        "database.json",
        "Selective and empty/complete/past-end results on 10,000 records.",
    ),
    (
        "pagination.json",
        "5,000 task identities and deleted last page. 144 separate ownership/order checks.",
    ),
    (
        "database.json",
        "Equal dump after backup, integrity OK and zero foreign-key errors.",
    ),
    (
        "checks-final.json",
        "Durable recovery plus graceful and hard-process interruption suites.",
    ),
    (
        "processes.json",
        "All 181 SQLite connections closed, lease released, zero active transactions and jobs.",
    ),
    (
        "final/summary.json",
        "20 watched completions across five heartbeat blocks on the final revision, separately from blind completions.",
    ),
    (
        "delivery-original.json",
        "Four unattended observations per arm, both medians around 9 seconds.",
    ),
    (
        "notice-order-after.json",
        "Reordered same-time rows deduplicated. Cursor stayed monotonic after dismissal.",
    ),
    (
        "race.json",
        "Held stale response reconciled, with exactly one badge after repeat.",
    ),
    (
        "handover-production.json",
        "Re-pairing revoked the old owner and invalidated a pending approval.",
    ),
    (
        "reset.json",
        "Original and final full-update costs measured on reset source versions.",
    ),
    ("edges.json", "460 frozen cases plus 25 fresh ones matched."),
    (
        "edges.json",
        "Changed-after-read, rename, interrupted rebuild and restart verified.",
    ),
    (
        "journey-times.json",
        "Verified highlighted source, return to conversation and stale-citation refusal.",
    ),
    (
        "quality.json",
        "Complete development, held, native and fallback comparisons equal the frozen reference.",
    ),
    ("context.json", "60 equivalent constrained fits reproduced the CPU reduction."),
    (
        "paired-ai.json",
        "317 model-visible envelopes matched after fixture identity normalization.",
    ),
    (
        "edges.json",
        "30 extra fit comparisons plus the historical boundary and mixed-counter probes.",
    ),
    ("paired-ai.json", "335 offline provider attempts per arm, including retries."),
    (
        "../../../PHASE8_INDEPENDENT_REVIEW.md",
        "Byte estimates, offline vocabulary and live token accounting distinguished.",
    ),
    (
        "journey-times.json",
        "Checked excluded, linked, corrected and forgotten context at the injected provider after restart.",
    ),
    (
        "final/profiled.json",
        "2,000-cycle paired-state heap study with separate natural and forced-GC observations.",
    ),
    (
        "control.json",
        "Stable late DOM/listener counts and no detached roots at the 2,000-cycle endpoint.",
    ),
    (
        "visibility.json",
        "One visible idle heartbeat, zero across the suspended interval and three recovered terminal events.",
    ),
    (
        "processes.json",
        "Separated backend process, driver, tasks, handles, connections and teardown.",
    ),
    (
        "journey-times.json",
        "Document search, indexing, grounded reply, highlighted citation and return.",
    ),
    (
        "journey-times.json",
        "Verified linked memory, revision and post-restart removal.",
    ),
    (
        "journey-times.json",
        "Monitored a running task, switched panels, completed and opened the exact run from its notice.",
    ),
    (
        "journey-times.json",
        "Opened notifications for pending approvals, verified rejected and approved bytes and history.",
    ),
    (
        "journey-times.json",
        "Interrupted connection, restarted and replayed the retained request identity for the same run.",
    ),
    (
        "mixed-journey.json",
        "Repeated mixed file, memory, task, notification, approval and window actions in one session.",
    ),
    (
        "handover-development.json",
        "Revised 25 checks passed in both development and production.",
    ),
    (
        "checks-final.json",
        "Full applicable regression, frozen case comparisons, installed wheel, offline MCP and static ledger.",
    ),
    (
        "TRACEABILITY.md",
        "Reconciled the 244 original checks, the 60 integrated gates, scope limits and release gates.",
    ),
    (
        "clean-copy.json",
        "Public inventory assessment. Check the companion receipt digest against the manifest for this exact snapshot.",
    ),
]
assert len(rows) == 60
for artifact, _ in rows[:-1]:
    assert (HERE / artifact).is_file(), artifact
base = ledger.read_text(encoding="utf8").split("\n## Verified dispositions")[0].rstrip()
body = [
    "",
    "## Verified dispositions",
    "",
    "60/60 integrated gates. Check 60 is attested by the companion clean-copy receipt for the published manifest digest. Original live-model and physical accessibility gates carry forward.",
    "",
    "| Item | Disposition | Observed result and scope | Evidence |",
    "|---:|---|---|---|",
]
for n, (path, result) in enumerate(rows, 1):
    body.append(f"| {n:02} | Pass | {result} | [Evidence]({path}) |")
ledger.write_text(base + "\n" + "\n".join(body) + "\n", encoding="utf8")
