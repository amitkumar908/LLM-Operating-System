# Phase 6 engineering verification

The final acceptance review repeats execution, crash recovery, browser and workload verification on the corrected grounding implementation. [Final results and acceptance matrix disposition](PHASE6_ACCEPTANCE.md)

The subsequent Phase 6.1 grounding cycle retained the existing execution lifecycle, permission boundary and provider-call budget. Its report covers the final regression reruns, multi-passage retry and source-revocation checks. [Phase 6.1 verification](PHASE61_GROUNDING.md)

The measurements below record the developer baseline. The independent review reproduced the core tests, identified a browser restart failure and added process-crash, admission, disconnect, cancellation and grounding experiments. Its conclusion is partial verification pending retrieval corrections. [Independent results, reproduction commands and all 25 scenarios](PHASE6_INDEPENDENT_REVIEW.md)

The Phase 6 working tree builds on private checkpoint `36eff3ec1f347578285c142f8bef18752f73d4c0`. The target is the single-owner local desktop on Windows. All Phase 6 evidence below uses synthetic files and deterministic offline providers. The owner has authorized implementation and requested independent review before further development.

## Implementation and acceptance

| Subdivision | Change and reason | How it was exercised |
|---|---|---|
| P06.01A | Traced HTTP correlation, detached reply waiters, agent lock, workers, storage, approvals and shutdown. | Compared the previous lifecycle with the production routes and the original slow-provider experiment. [Sequence diagrams](EXECUTION_ARCHITECTURE.md) |
| P06.01B–C | Extended the existing run table with guarded transitions, workspace-scoped unique client keys and input fingerprints. | Six concurrent requests and six competing SQLite writers each created one run. A different input conflicted. Two different keys for the same prompt both completed. Replay survived restart and loss of the configured model. |
| P06.01D–E | Bounded admission and typed run/status/list/events/cancel APIs. Both older HTTP turn routes delegate to the same scheduler. | Queue overload returned 429 and preserved row count. A queued deadline expired before provider start. Saved turns retained conversation order. |
| P06.02A | Retrieved candidates pass through exact quote selection, containing-line checks and source/version revalidation. | Positive synthetic answers resolved to matching current bytes. Changed sources became unavailable. All 24 frozen missing-information prompts across development and confirmation retrieved candidates and abstained even when the fixture selector proposed unrelated text. |
| P06.02B–C | Reused rehearsal previews and one-use receipts. Persisted intent before filesystem publication and verified the postcondition afterward. | Simultaneous confirmations, changed bytes, replaced identity, rejected/cancelled/expired authority, failed replacement, create, edit and rename were exercised. Tests checked the complete contents of disposable target directories. |
| P06.03A | Cancellation acknowledges intent before cleanup. Worker checks span provider, retry, tool and retrieval boundaries. | A fixture swallowed the first cancellation signal and returned late. Its answer was discarded. A queued cancellation made zero provider calls. Cancelling through the new API gave a connected compatibility waiter its typed cancellation outcome. |
| P06.03B | Stored ordered sanitized events. The client resumes by cursor, run ID or original client UUID. | Read successive pages and terminal events after restart. Chrome refreshed during active work, paired again and cancelled the original run with one provider invocation. |
| P06.03C | The leased store recovers incomplete runs and inspects committed file intents. | Restarted twice after interrupted admission and several publication states. A dedicated child process called the real file executor, then exited before the SQLite outcome commit. Recovery found the verified bytes and same-key replay performed zero further writes. |
| P06.04 | Saved Terminal submits asynchronously, displays status, events and sources, and can cancel. Actions recovers the last rehearsal ID. | Production browser bundle exercised submission, refresh, restored transcripts, cancel, evidence inspection, approval, rejection and failure rendering. |
| P06.05 | Added workflow, concurrency, crash, UI and resource checks. | Automated commands, results and remaining release obligations follow. |

**I10 disposition.** The original waiter can return 504 with a run location while work continues. Retrying with the same UUID while the provider was paused joined the original run. One provider call produced one outcome. A completed temporary response expired without triggering a second execution. Saved responses remained available subject to the existing privacy and source rules. Unkeyed legacy clients must retain and reuse a request identity to get this guarantee.

### Coverage of the 25 requested scenarios

| Scenarios | Evidence in the automated suite |
|---|---|
| 1–4, normal and duplicate/conflicting submissions | Admission and replay integration plus database-writer contention. Checked provider call count, response, row identity, conflict and independent second request. |
| 5–9, timeout, overload and cancellation | Original 504→same-key retry, full queue, cancelled waiter, repeated cancellation, cleanup and late reply. |
| 10–12, reconnect, restart and pending approval | Real Chrome refresh, repeated startup and cancellation before confirmation. Old authority cannot act. |
| 13–17, concurrent/stale/rejected/approved/uncertain edits | Receipt race counted actual dispatches. Tests compared exact bytes and directory contents. Production staging/replacement failure and abrupt exit after successful publication were separate cases. |
| 18–21, answer, abstention, isolation and ordering | Versioned source round trip, frozen negatives, cross-workspace status/event/cancel 404, ordered two-turn transcript. |
| 22–25, cleanup, shutdown, late response and compatibility | 120-run resource sampler, closed admission and joined active tasks, cancellation-resistant provider, successful and typed failing legacy callers. |

[Workflow tests](llm-os/tests/test_phase6_workflows.py) · [Process crash fixture](llm-os/tests/smoke/phase6_crash.py) · [Browser tests](llm-os/tests/smoke/phase2.py)

## Measured performance

The sampler submitted 20 individual requests and 20 bursts of five. Each submission used one UUID and one equivalent retry. It cancelled two requests per burst and used an offline provider with an asynchronous 15 ms fixture delay. Measurements include application checks, SQLite transactions and in-process ASGI transport. They exclude network transit to a real model.

| Measurement in milliseconds | Samples | p50 | p95 |
|---|---:|---:|---:|
| Submit | 120 | 8.969 | 10.394 |
| Equivalent retry | 120 | 3.755 | 5.287 |
| Committed event to observation | 520 | 22.721 | 120.535 |
| Queue wait for runs that started | 100 | 77.478 | 146.160 |
| Start to terminal state | 100 | 24.985 | 49.004 |
| Separate durable SQLite update | 40 | 4.208 | 5.104 |
| Cancel request to acknowledgement | 40 | 12.713 | 14.541 |
| Cancel request through worker join | 40 | 19.262 | 26.494 |

80 runs completed and 40 were cancelled. At sampling points the maximum was 4 queued and 5 owned jobs, with 10 asyncio tasks including test and runtime tasks. After each of 40 batches, owned jobs, in-flight identities and active history transactions returned to zero. Shutdown left zero new asyncio tasks. First, peak sampled and final process working sets were 60.46, 62.04, 62.04 MiB. The process used 5.328 CPU seconds in 6.082 elapsed seconds (87.6% of one logical core). The small working-set increase includes runtime and SQLite allocations. A short sample cannot establish a long-term memory ceiling.

Event latency includes time before the fixture issued its first poll. The saved Terminal polls at 250 ms and can therefore display a transition later. The SQLite figure times a small durable revision update independently of admission. CPU includes the client and measurement harness in the same process. [Raw results](llm-os/evals/reports/phase6.json) · [Reproduction](llm-os/evals/phase6.py)

## Regression results

| Verification | Result |
|---|---|
| Full backend | 417 passed, one existing optional Matrix skip |
| Phase 6 workflow tests | 21 passed, plus one separate hard-process crash smoke |
| Phase 5 | 36 passed in normal order and 36 in reverse |
| Existing permissions / agent reliability / provider, tool and API contracts | 54/54, 55/55 and 100/100 |
| Original offline AI evaluation | 60/60 |
| Independent routing | 38/38 discovery and 24/24 confirmation |
| Production browser and protocol | 12/12, including the new reconnect/cancel/source workflow |
| Builds and installed artifacts | Frontend and bridge production builds passed. Installed-wheel startup and the separate offline MCP process smoke passed. |
| Static checks | Touched Python passed Ruff. Whole backend retains 25 pre-existing findings in untouched files. Git whitespace checked across tracked and new text. |

During implementation the regressions caught an unintended legacy input limit and a missing-configured-directory startup problem. The fixes preserve the existing typed context-limit response and allow a metadata-only receipt scope when configured documents do not yet exist. Two older tests coordinated concurrent provider calls. Their revised fixtures verify the original revision-conflict and deletion/isolation assertions under the single-provider scheduler. A final test placement error was corrected before the reported verification.

## Remaining limits and Phase 7 prerequisites

- Authorization is one paired OS owner per pinned workspace. Conversations within that scope are accessible to that owner. Multiple OS users, hostile local writers, uncooperative external services and multi-host scheduling need different guarantees.
- The file intent proves an observable postcondition. It cannot attribute identical bytes to a particular writer. A missing, mismatched or inaccessible postcondition is uncertain. Recovery performs no automatic replay. Atomic replacement and final version checks still have a filesystem boundary with independent OS writers. Keep real personal document writes disabled.
- Rehearsal defaults to a fresh temporary workspace. To inspect the same sandbox after process loss, start with the same rehearsal UUID and OS temp location. OS cleanup or manual removal can make that evidence unavailable. A crash during staging can leave a private scratch file outside the document tree.
- Event polling is authenticated and resumable. It has polling latency. The 120-run measurement used a single process and local disk, with no long-duration soak or actual inference. Short synchronous SQLite writes can delay the event loop while storage is busy.
- Quotation membership, version and permission checks establish provenance. Relevant interpretation still depends on question wording and the selector. Conservative lexical checks can abstain on paraphrases and can accept a misleading but lexically similar passage. Multiple selected accounts are shown separately for review. The 24 negative cases and positive synthetic controls do not measure general semantic accuracy.
- Phase 7 requires independent Phase 6 review, resolution of blocking findings and explicit owner authorization. It can then build on the verified API and event ordering. P04.03 remains mandatory on the exact integrated candidate at P10.02 with its original thresholds. Live model quality was outside this fixture-based verification.

## Changed files

| Change | Directory | Files |
|---|---|---|
| Modified | Repository root | `DATABASE_DESIGN.md`, `PROJECT_MASTER_PLAN.md`, `README.md` |
| Modified | llm-os | `SECURITY.md` |
| Modified | llm-os/nanobot/agent | `inference.py`, `run.py` |
| Modified | llm-os/nanobot/api | `actions.py`, `application.py`, `execution.py`, `library.py`, `lifecycle.py`, `security.py` |
| Modified | llm-os/nanobot/bus | `events.py` |
| Modified | llm-os/nanobot | `server.py` |
| Modified | llm-os/nanobot/session | `continuity.py`, `storage.py` |
| Modified | llm-os/tests/smoke | `phase2.py`, `verify_phase3.py` |
| Modified | llm-os/tests | `test_phase2_contracts.py`, `test_phase5_application.py`, `test_phase5_review.py` |
| Modified | os_frontend/src | `api.ts` |
| Modified | os_frontend/src/components | `Actions.tsx` |
| Modified | os_frontend/src/components/apps | `Terminal.tsx` |
| Modified | os_frontend | `vite.config.ts` |
| Created | Repository root | `API_REFERENCE.md`, `EXECUTION_ARCHITECTURE.md`, `RELIABILITY_EVALUATION.md` |
| Created | llm-os/evals | `phase6.py` |
| Created | llm-os/evals/reports | `phase6.json` |
| Created | llm-os/nanobot/agent | `progress.py` |
| Created | llm-os/nanobot/api | `file_runs.py`, `rehearsal.py`, `run_service.py`, `runs.py` |
| Created | llm-os/nanobot/session | `grounding.py`, `run_store.py` |
| Created | llm-os/tests/smoke | `phase6_crash.py` |
| Created | llm-os/tests | `test_phase6_workflows.py` |
| Created | os_frontend/src/components/apps | `SavedRuns.tsx` |

[Design and interview questions](EXECUTION_ARCHITECTURE.md) · [API reference](API_REFERENCE.md)

## Windows verification

From the repository root with the existing offline environment, run the following in PowerShell. All test commands use temporary synthetic data.

```powershell
$py = (Resolve-Path llm-os/.venv/Scripts/python.exe).Path
foreach ($suite in 'core','phase5','phase6','permissions','reliability','contracts','recovery','browser') {
    & $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py $suite
    if ($LASTEXITCODE) { throw "Failed $suite" }
}
& $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py phase5 --reverse
& $py -I -X utf8 llm-os/evals/phase6.py
& $py -I -X utf8 llm-os/tests/smoke/verify_phase4_install.py wheel
& $py -I -X utf8 llm-os/tests/smoke/verify_phase4_install.py mcp
npm.cmd --prefix os_frontend run build
npm.cmd --prefix llm-os/bridge run build
git diff --check
```

Build the frontend before the browser suite in a clean checkout. The frozen AI/routing replay commands are in the [offline evaluation runbook](llm-os/evals/README.md#install-and-verify-offline).

For a manual file exercise, start a local interactive server with a new temporary rehearsal UUID. Pair the desktop, create a synthetic file through Actions, inspect its preview, approve once, then request an edit and reject it. Restart with the same UUID to inspect the status. The offline tests exercise the inference controls without requiring a model.

```powershell
$py = (Resolve-Path llm-os/.venv/Scripts/python.exe).Path
$rehearsal = [guid]::NewGuid().ToString()
Push-Location llm-os
& $py -m nanobot.server --rehearsal --rehearsal-id $rehearsal
Pop-Location
```

Recommended future checkpoint subject: `feat: add durable idempotent runs, verified rehearsal edits and interruption recovery`.
