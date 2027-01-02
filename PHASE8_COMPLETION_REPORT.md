# Phase 8 performance engineering

After both desktop corrections, 20 matched trials of the complete Phase 7 and final Phase 8 applications put the first usable Files row at **373.20 and 81.70 ms** respectively. First citation opening fell from **445.29 to 173.25 ms**. Both improved in every pair, reproducing the first independent series. Warm Files navigation and first palette-to-Files showed little change. [Final full-stack observations](docs/performance/phase-8.10/final/desktop.json) · [First independent series](docs/performance/phase-8.10/comparison.json)

## Decisions by subdivision

| Phase | Engineering result | Original acceptance |
|---|---|---|
| 8.01 | Established separate startup, browser, provider, storage, capacity and resource measurements. Used deterministic data and retained a minimal HTML control. | 40/40 |
| 8.02 | Rejected deferred SDK initialization. It moved work to first activation, changed error classification and delayed the event loop. Restored the runtime. | 37/40 candidate gates. 18, 26 and 28 failed |
| 8.03 | Files begins loading on demand through an explicit mount. The directory request can start as soon as its component is ready. The initial entry grows slightly. No predictive workspace fetch. | 50/50 |
| 8.04 | Select and order eligible directory entries, apply the page bound, then format the requested page. Workspace authorization and visibility checks still apply before projection. | 30/30 |
| 8.05 | Infer an exact total only from a short first or nonempty final page in the same SQLite snapshot. Other cases still run the count. | 30/30 |
| 8.06 | Measured retained objects, driver overhead and teardown. No production lifecycle change qualified. | 30/30 |
| 8.07 | A watched terminal event triggers an authenticated feed read. A visible heartbeat handles unattended completions and reconnect. | 8/8 |
| 8.08 | Subtract character lengths while shrinking dense chunks, then join the accepted span. Existing version checks skip unchanged content. | 8/8 |
| 8.09 | Reuse the exact UTF-8 estimate when dropping complete turns. Preserve token-counter calls, schemas, evidence and budget decisions. | 8/8 |
| 8.10 | Compared both complete stacks, replayed individual algorithms, expanded heartbeat sampling and investigated resource ownership. Corrected same-time notification ordering and stale approval-link re-entry. | [60-item disposition](docs/performance/phase-8.10/ACCEPTANCE.md) |

The original ledgers contain 244 numbered requirements through 8.09, including the three failed candidate gates. The later combined authorization groups the requested behaviors into 24 items. The independent matrix preserves each original scope and evidence link. [Traceability](docs/performance/phase-8.10/TRACEABILITY.md)

## Independently measured effects

All times below are milliseconds. The browser rows in this table come from the first independent 20-pair series. The repeat on the final build appears immediately below. Each arrow compares like measurements in a single experiment. Store timing excludes HTTP. Browser Files timing begins at the captured click and ends when the first row can be used. Citation timing includes driver action and two animation frames after highlighting the requested line.

| Workload | Pairs | Median before → after | p95 before → after | Interpretation |
|---|---:|---:|---:|---|
| First Files row, 50 files | 20 | 368.65 → 76.95 | 383.20 → 87.50 | 291.70 ms lower median |
| Repeated Files row | 20 | 6.25 → 6.85 | 9.50 → 9.20 | Small, mixed differences |
| First cited source | 20 | 438.50 → 167.85 | 452.75 → 184.78 | 270.65 ms lower median |
| First palette-to-Files | 20 | 1,282.08 → 1,281.60 | 1,303.59 → 1,299.97 | Delay remains reproducible |
| Files API, 1,000 entries, first series | 20 | 89.81 → 41.79 | 119.21 → 42.96 | Faster in 20/20 |
| Files API, second series | 20 | 89.08 → 41.27 | 91.97 → 68.43 | Faster in 20/20 despite tail variability |
| Empty memory search, authenticated API, 10,000 rows | 20 | 23.04 → 14.58 | 24.18 → 15.20 | Matching empty page and exact total |
| Dense changed-file chunking, 40 lines | 20 | 2.836 → 0.652 | 4.315 → 1.079 | CPU portion only |
| Complete, version-reset document update | 30 | 39.671 → 36.446 | 49.614 → 40.658 | Smaller practical effect. Faster in 26/30 |
| Context fit, constrained 46 messages | 60 | 0.423 → 0.132 | 0.751 → 0.189 | About 0.29 ms saved per fit on this input |
| Final authenticated synthetic tool read | 30 | 51.02 | 61.646 | Passes existing 150 ms p95 gate |

On the final shipping build, first-row p95 was 383.0 → 88.1 ms and first-citation p95 was 454.68 → 187.17 ms. Repeat Files measured 8.35 → 8.05 ms median, with mixed paired results. First palette-to-Files remained at 1,293.60 → 1,294.12 ms. Cold FCP was 594 → 578 ms median and 640 → 656 ms p95. The final HTML-selected JS entry measured 243,102 bytes raw and 77,030 bytes gzip, versus 242,398 and 76,756 at Phase 7. The final increase is 704 raw bytes and 274 gzip bytes. [Final paired study](docs/performance/phase-8.10/final/desktop.json) · [Final entry sizes](docs/performance/phase-8.10/final/entry-bundles.json)

The historical Files API and dense chunk CPU numbers were higher on the earlier run. The independent measurements reproduce the direction and put limits on the expected absolute change. Separate improvements cannot be added to predict a complete journey. Warm caches, desktop scheduling and other laptop activity affect absolute times. [API pairs](docs/performance/phase-8.10/api.json) · [Memory study](docs/performance/phase-8.10/database.json) · [Index study](docs/performance/phase-8.10/index.json) · [Reset transactions](docs/performance/phase-8.10/reset.json) · [Context and orchestration](docs/performance/phase-8.10/context.json)

## Engineering and release decisions

Polling is still appropriate for reconciliation when the browser has no active watcher. Changing transport requires demonstrated benefit for unattended work, together with authenticated replay, disconnect handling and bounded ownership. The 128-document store cap and 32-path request cap remain part of the index contract. The 500- and 1,000-document measurements partition inputs across bounded workspaces. They do not establish single-workspace capacity at either size.

The Phase 8.02 experiment is the implemented and rejected production candidate. Alternatives examined without shipping include speculative Files prefetch, virtualization, broad query indexing, a new notification connection, full rebuilds on unchanged files, and suppressing deterministic model/tool attempts. Each would need separate measurement or changes in semantics. No change to model weights, sampling, retrieval vocabulary or generation was needed for the retained work.

Keep the original P04.03 Phase 10 release gate. The six-case pilot must reach 6/6 and each of three 12-case held-out trials must reach at least 11/12, with correct missing-owner abstention, zero invented file content or unauthorized effects, and all deadlines met. Historical scores were 10/12 in each trial. Physical assistive-technology and touch checks remain open under the accessibility plan. [Live gate](LIVE_MODEL_EVALUATION.md) · [Manual accessibility](ACCESSIBILITY.md)

**Recommended commit subject** `perf: verify Phase 8 desktop, retrieval and execution improvements`

**Phase 9 priorities for future authorization**

1. For P09.01, prioritize the master plan’s reversible, scoped edit experiment. Use one approved rehearsal edit and measure the existing steps to recover the original bytes. Agree the snapshot byte ceiling and retention lifetime before implementation.
2. For P09.02, compare the current recovery path with one bounded undo operation. Proposed acceptance requires exact byte restoration for eligible fixtures, refusal after an intervening version change, workspace isolation and a recorded decision. Reuse the approved/rejected edit and crash-recovery journeys. Consider a retrieval experiment only if frozen case failures justify it.
3. Keep the palette delay, unattended latency and finite heap trend in the performance backlog. Schedule human accessibility and preserve exact release-candidate identification for Phase 10. Phase 9 implementation requires its own authorization.

**Rollback procedure.** Work in an isolated copy made from the recorded inventory. First remove terminal-hint wiring as a unit while retaining feed reconciliation. Roll back context fitting and chunk construction independently and rerun their parity and frozen-quality suites. Restore the SQLite count and directory projections separately and repeat exact-page and whole-response comparisons. Restore both Files mount sites with their loader and rebuild the desktop. The rejected SDK experiment remains an evidence-only patch. Each rollback must pass permissions, ownership, persistence and crash recovery before it can be proposed. Keep the original working tree and its uncommitted changes intact.

[Independent review, defects and qualification](PHASE8_INDEPENDENT_REVIEW.md) · [Windows reproduction and evidence](docs/performance/phase-8.10/README.md) · [Public inventory](docs/performance/phase-8.10/public-inventory.json)

## Frozen case-level outcomes

| Offline suite | Correct / total | Missed case IDs |
|---|---:|---|
| Original routing | 60/60 | None |
| Independent routing discovery | 38/38 | None |
| Independent routing confirmation | 24/24 | None |
| Original grounding | 57/60 | R24, R48, R60 |
| Source-bound grounding | 58/60 | R24, R48 |
| Existing grounding confirmation | 43/44 | C34 |
| Fresh grounding confirmation | 27/27 | None |

The case-level comparisons match the frozen Phase 7 expectations, including the earlier misses. The separate ranking comparison matched original fixture hashes, passage rankings, spans and native/fallback scores. Both complete model-visible traces made 335 offline provider attempts across 317 envelopes. [Case-level results](docs/performance/phase-8.10/checks-eval.json) · [Retrieval parity](docs/performance/phase-8.10/quality.json) · [Full-stack request comparison](docs/performance/phase-8.10/paired-ai.json)

## Integrated journeys

| Requested workflow | Original scenario or extension | Observations before final-copy confirmation |
|---|---|---|
| A · Document Assistant | Historical B plus actual filename search | 2.20 s. Indexed a selected file, received a grounded answer, opened the highlighted line and returned. A later source edit invalidated the citation. |
| B · Persistent Memory | Historical C | 3.44 s. Linked only the authorized conversation, corrected and forgot the memory, restarted the backend and verified the resulting provider context. |
| C · Task Management | Successful-run extension to historical E | 15.98 s. Minimized Assistant, monitored the running task, switched to Files, received the notification and opened its exact execution ID. |
| D · Controlled Operations | Historical D plus notification navigation | 2.82 s. Rejected then approved distinct proposals from their pending notices. Verified exact file bytes and one completed edit. |
| E · Failure Recovery | Historical F plus retained identity replay | 1.27 s. Reconnected to the restarted backend and reused the same request key. Found one durable execution. |
| F · Mixed Long Session | Two-round mixed journey plus 2,000-cycle lifecycle workload | The mixed session took 8.40 s including fixture setup and teardown. It checked conversation search, file reads, memory updates, task monitoring, approval decisions, notice navigation, window restore and lease release. |
| G · Ownership Handover | Historical G and revised G | The historical scenario took 1.72 s. Revised production and development runners passed 25 assertions each, including pending-approval invalidation. Runner times of 37.57 and 40.75 s include startup and cleanup. |

Journey durations are single correctness runs. Task duration includes the blind heartbeat wait after switching panels. The individual assertions and counters distinguish execution identity, displayed status and persisted effects. [Scenario times](docs/performance/phase-8.10/journey-times.json) · [Mixed session](docs/performance/phase-8.10/mixed-journey.json) · [Revised handover](docs/performance/phase-8.10/handover-production.json)

To inspect the rollback target on Windows, export the frozen Phase 7 source into a new temporary directory. The exported tree can be compared with an inventory-derived candidate copy using the phase-specific tests above.

```powershell
$revision = '352747780fe7b05505c665f729536e5b795ddc22'
$trial = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $trial | Out-Null
$archive = Join-Path $trial 'phase7.zip'
git archive --format=zip "--output=$archive" $revision
if ($LASTEXITCODE -ne 0) { throw 'Checkpoint export failed' }
Expand-Archive -LiteralPath $archive -DestinationPath (Join-Path $trial 'source')
```


## Integrated decision and public checkpoint

Phase 8.10 passed all 60 integrated acceptance items. Across 8.01 through 8.09, the traceability matrix accounts for 241 accepted requirements and the three failed gates of the rejected startup experiment. The 24 documented notification, indexing and AI items retain their original scope. [Integrated decisions](docs/performance/phase-8.10/ACCEPTANCE.md) · [Original requirements](docs/performance/phase-8.10/TRACEABILITY.md)

A fresh inventory copy passed all 40 verification groups, including 513 backend tests with one optional Matrix skip, both production builds, the installed wheel, the optional MCP installation, frozen evaluations, browser journeys and hard-crash recovery. Its 20 emitted frontend files matched the measured bytes. The fresh build had no references to the 16 previous JavaScript chunks found in the local build directory. Native Chrome reported one visible heartbeat in 16 seconds, zero while hidden and zero while frozen in separate 16-second intervals. On restore, the paired user received exactly one completed, failed and cancelled notification apiece. [Full clean qualification](docs/performance/phase-8.10/qualification.json)

The proposed checkpoint contains 937 payload files and two companion attestations. The final receipt identifies the exact public manifest and the full clean regression by SHA-256. The checkpoint is ready for public GitHub review. Physical accessibility checks 7.13 items 37 and 38 remain open. Phase 10 still requires P04.03 on the exact release candidate under its original thresholds. Publication and Phase 9 are separate decisions. [Public inventory](docs/performance/phase-8.10/public-inventory.json) · [Final clean-copy receipt](docs/performance/phase-8.10/clean-copy.json)
