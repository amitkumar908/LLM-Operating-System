"""Join the original numbered scopes and their own evidence to the integrated ledger."""

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHASES = [
    (
        "Audit samplers and deterministic workload",
        "Historical observations at the frozen revision",
        "environment.json",
    ),
    (
        "Deferred provider initialization experiment",
        "Experiment-only candidate. Runtime restored to its Git blob",
        "static.json",
    ),
    (
        "Files route and window mount",
        "Fresh 20-pair full-stack comparison. Warm and cold behavior differ",
        "desktop.json",
    ),
    (
        "Bounded directory projection and authenticated API",
        "Two fresh series with 20 pairs per size",
        "api.json",
    ),
    (
        "SQLite memory page and exact counts",
        "Fresh ordered query and backup checks",
        "database.json",
    ),
    (
        "Desktop and server ownership scopes",
        "Extended CDP observation and shutdown census",
        "control.json",
    ),
    (
        "Terminal hint and authenticated feed",
        "Watched and unattended events measured separately",
        "delivery-final.json",
    ),
    (
        "Incremental versioned lexical index",
        "Parity, reset updates and separate scoped datasets",
        "index.json",
    ),
    (
        "Complete-turn context fitter",
        "Offline byte estimator and complete request comparisons",
        "context.json",
    ),
]


def requirements(text):
    return {
        int(k): v.strip()
        for k, v in re.findall(r"^(\d{1,2})\. (.+)$", text, re.MULTILINE)
    }


def historical_evidence(text, n):
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        columns = [x.strip() for x in line.strip("|").split("|")]
        if not re.fullmatch(r"\d[\d ,–-]*", columns[0]):
            continue
        for part in columns[0].split(","):
            ends = [int(x) for x in re.split("[-–]", part.strip())]
            if ends[0] <= n <= ends[-1]:
                return " · ".join(columns[1:])
    return "[Scope and phase evidence](ACCEPTANCE.md)"


def make():
    verified = {
        7: [
            (
                "delivery-final.json",
                "20 watched plus four unattended samples per version",
            ),
            (
                "../phase-8.07/README.md",
                "Five transports evaluated by delivery, connection and ownership costs; only the polling design was shipped",
            ),
            (
                "comparison.json",
                "Early authoritative read won all 20 matched watched comparisons",
            ),
            (
                "notice-order-after.json",
                "Equal timestamps exposed a defect. Corrected sequence order, dismissal and bounded independent streams passed",
            ),
            (
                "visibility.json",
                "Three blind terminal outcomes recovered once after restore; revised handover covered owner rotation",
            ),
            (
                "../phase-8.07/candidate.json",
                "Historical idle CPU/RAM and separate fresh visible/hidden request counts; no energy measurement",
            ),
            (
                "profiled.json",
                "Extended original 1,000-cycle comparison to 2,000 cycles",
            ),
            (
                "../../../PHASE8_INDEPENDENT_REVIEW.md",
                "Retained hint and heartbeat; reported correlated blocks and blind delay",
            ),
        ],
        8: [
            (
                "index.json",
                "Scoped SQL, transaction, read, chunk and search measurements",
            ),
            ("index.json", "Four dataset sizes; the largest uses eight capped scopes"),
            (
                "index.json",
                "Recorded changed, unchanged duplicated selection and explicit rebuild separately",
            ),
            ("reset.json", "30 identical reset-update pairs and 460 chunk comparisons"),
            (
                "edges.json",
                "Duplicate versions, stale reads, rollback, rename, reopen and deletion passed",
            ),
            (
                "index.json",
                "Event-loop probe and transaction boundaries; no change to executor ownership",
            ),
            (
                "quality.json",
                "Frozen ranks, spans, native/fallback and original corpus hash matched",
            ),
            (
                "../../../PHASE8_COMPLETION_REPORT.md",
                "Retained CPU optimization; qualified full-update effect and caps",
            ),
        ],
        9: [
            ("context.json", "Collected context timings, envelope and schema sizes"),
            (
                "paired-ai.json",
                "317 model-visible requests matched; no call suppression",
            ),
            (
                "comparison.json",
                "60 corresponding constrained inputs preserved exact fit outputs",
            ),
            (
                "context.json",
                "Bytes and estimator method recorded; no provider-reported live usage",
            ),
            (
                "checks-eval.json",
                "Case-level misses compared; permissions and memory have separate regression groups",
            ),
            (
                "paired-ai.json",
                "335 attempts per complete stack and 30 tool reads per version",
            ),
            (
                "checks-final.json",
                "Offline backend, browser, recovery, packaging and build verification",
            ),
            (
                "../../../PHASE8_INDEPENDENT_REVIEW.md",
                "Separate engineering and live gate decisions",
            ),
        ],
    }
    out = [
        "# Requirement traceability",
        "",
        "The numbered requirement is the original scope. The phase-local evidence column retains its own test and disposition. The cross-check column points to this review’s measurements, with their limits. An individual acceptance from an earlier phase is credited to that phase’s evidence.",
        "",
    ]
    for idx, (implementation, limit, receipt) in enumerate(PHASES, 1):
        phase = f"phase-8.{idx:02}"
        text = (HERE.with_name(phase) / "ACCEPTANCE.md").read_text(encoding="utf-8-sig")
        req = requirements(text)
        assert len(req) == [40, 40, 50, 30, 30, 30, 8, 8, 8][idx - 1], (phase, len(req))
        out.extend(
            [
                f"## Phase 8.{idx:02}",
                "",
                "| ID and original scope | Implementation | Phase-local test and actual result | Independent cross-check and limitation | Disposition |",
                "|---|---|---|---|---|",
            ]
        )
        for n, scope in req.items():
            if idx in verified:
                receipt, limit = verified[idx][n - 1]
            evidence = historical_evidence(text, n)
            evidence = re.sub(
                r"\]\(([^)]+)\)",
                lambda m, phase=phase: "](../" + phase + "/" + m[1] + ")",
                evidence,
            )
            disposition = (
                "Failed candidate gate, rejected"
                if idx == 2 and n in (18, 26, 28)
                else "Accepted in original ledger"
            )
            out.append(
                f"| {n:02}. {scope} | {implementation} | {evidence} | {limit}. [Receipt]({receipt}) | {disposition} |"
            )
        out.append("")
    out.extend(
        [
            "## Combined authorization for 8.07–8.09",
            "",
            "The available authorization specifies delivery strategies, ordering, ownership and idle cost. The indexing scope specifies four scales, frozen retrieval, version validation and deletion. AI scope specifies context/tool/call costs, grounding, budgets and estimated versus actual tokens. The three eight-item ledgers group these requirements. The detailed 30-item proposals are unavailable as complete approved ledgers. Their numbering and acceptance totals cannot be reconstructed. The cross-phase requirements for baselines, experimental isolation, comparison, rejection, evidence, documentation and regression apply to each group.",
            "",
            "The broader notification scope needed an explicit reordered equal-time feed test. That check failed during this review and now passes. New retrieval cases cover interrupted transactions and a file changing after the authorized read. New context cases compare empty and oversized histories. The ledger of 24 is defensible at its stated granularity, subject to the workload, visibility and live-model limits in the independent report.",
            "",
            "## Integrated decisions",
            "",
            "The 60 integrated dispositions, supporting artifacts and remaining limitations are recorded beside their original numbered requirements. [Integrated acceptance](ACCEPTANCE.md)",
        ]
    )
    (HERE / "TRACEABILITY.md").write_text("\n".join(out) + "\n", encoding="utf8")


if __name__ == "__main__":
    make()
