# Phase 9 completion report · reversible workspace edits

**Decision: reject the guarded undo candidate.** The tested desktop could show the exact original bytes and obtain independent approval. On this Windows host, the protected file handle needed to exclude a conflicting save also prevented the existing publisher from replacing the file. All 11 representative documents remained in their edited state. Nothing in the production backend, desktop, dependency files or database schema was changed. The candidate can be rebuilt from its archived patch against Phase 8 commit `58e170df75b9c87d566abb72ff125f028fbf6b52`. [Candidate](docs/phase-9/phase-9.02/candidate.diff) · [Architecture and diagrams](REVERSIBLE_ACTIONS_ARCHITECTURE.md)

## Acceptance and practical value

| Subdivision | Passed | Failed | Not fully demonstrated |
|---|---:|---:|---:|
| P09.01 · define and measure | 20/20 | 0 | 0 |
| P09.02 · implement and evaluate | 41/60 | 10 | 9 |
| Combined | **61/80** | **10** | **9** |

The original master-plan obligations are fulfilled by choosing one hypothesis with a baseline and cost ceiling, running the scoped experiment, and recording the decision. The 61 completed checks do not override a failed mandatory restore. The nine uncredited items cover successful concurrent publication and double-click behavior, delayed responses after a newer terminal result, post-publication crash recovery and consumption, and successful restore interactions with notifications, indexing and citations. Two passed P09.02 checks concern the final retained product. [P09.01 decisions](docs/phase-9/phase-9.01/ACCEPTANCE.md) · [P09.02 decisions](docs/phase-9/phase-9.02/ACCEPTANCE.md) · [Predeclared plan](PHASE9_REVERSIBLE_ACTIONS_PLAN.md)

Previously, a user needed an independent copy of the original, a second edit and a second approval. A consumed preview returned 404. With known original bytes, the automated API restored 11/11 controls. The manual browser path from Approvals required six control interactions through confirmation and one additional click to close. A pasted CRLF example became LF. The candidate offered two controls through confirmation, supplied the before-image itself, and showed all 11 previews exactly. It delivered **zero successful end-to-end restorations**. Human decision and typing time were unmeasured. [Baseline](docs/phase-9/phase-9.01/baseline.json) · [Browser control](docs/phase-9/phase-9.02/browser-baseline.json) · [Browser candidate](docs/phase-9/phase-9.02/browser-candidate.json)

## Implementation, ownership and limits

Only the archived copy exposes the experimental action. Seven source files changed there: `api/actions.py`, `api/file_runs.py`, `api/lifecycle.py`, `api/owner_history.py`, the new `api/reversible.py`, `api/security.py` under `llm-os/nanobot`, and `os_frontend/src/components/Actions.tsx`. The candidate reused paired API admission, the existing rehearsal permission, original workspace resolver, approval receipt, durable request key, SQLite file intent, flushed same-volume publisher, task events and notification feed.

Only an opted-in, approved edit of an existing supported root-level file could acquire an original. The memory store bound original bytes and versions to owner, workspace, filename and operation. The bounds were 32,768 bytes per original, 256 KiB total original payload, 32 records and 30 minutes. A full store refused before writing. A rejected restore kept the snapshot eligible. An eight-full-record test, a 32-empty-record test, expiry sweep, supersession, owner replacement and shutdown verified those bounds. An owner re-pair or backend restart discarded snapshots. An explicitly authorized preview exposed content transiently. A synthetic original was absent from the SQL dump and five general API responses. An idle expired record may remain resident until the next 15-second sweep plus scheduling delay. Exact physical removal at 30 minutes and forensic erasure were unmeasured. [Store and API evidence](docs/phase-9/phase-9.02/trial.json) · [Disclosure and expiry](docs/phase-9/phase-9.02/retries.json)

A wrong owner returned 401. A new owner could not use the old receipt (409). Another workspace could not use the source run even with an identical filename and contents. The real-document profile refused restoration (403). The old edit approval could not approve undo. Expired receipts returned 410. Changed, deleted, renamed, same-byte replaced and superseded files refused restoration. The tests cannot identify every temporary change followed by restoration of identical observable bytes and metadata. [Conflict tests](docs/phase-9/phase-9.02/trial.json) · [Workspace boundaries](docs/phase-9/phase-9.02/boundaries.json)

## Filesystem finding and correction

The ordinary writer stages and flushes the output, checks the approved source again, then replaces its name. A protected read handle kept through this last step caused WinError 5 in an uncontended synthetic fixture. Releasing it before replacement would leave a gap in the version check. Allowing delete sharing did not make direct replacement succeed here and permitted the observed name to be moved and taken by another file while the handle remained open. No-overwrite publication preserved the live file but could not replace it. A park-then-create sequence exposed a missing pathname. These findings reject the tested designs on this host. They do not establish an impossibility result for other publication protocols. [Native observations](docs/phase-9/phase-9.02/boundaries.json)

There was a second defect in the first candidate. For an identical-content edit, its desired restore postcondition was already true. The publisher refused the restore with HTTP 403, yet hash-based recovery classified the run as completed. The corrected candidate rejects opt-in no-op edits with 409 before publication and creates no snapshot. The ordinary unprotected no-op remains supported (200). The final guarded experiment still failed for genuinely different bytes. [Before correction](docs/phase-9/phase-9.02/noop-before.json) · [After correction](docs/phase-9/phase-9.02/noop-after.json)

## Performance and resources

Two separate Python processes loaded the actual Phase 8 application and the corrected candidate. They alternated first position for 20 measured pairs per size after a discarded warm-up. Both used the same synthetic data, application-created rehearsal and authenticated in-process HTTP transport. Each process owned its own SQLite history. Storage and filesystem caches warmed naturally. The host's filesystem cache was uncontrolled. Values below are median / nearest-rank p95 milliseconds; raw pairs, extrema and median absolute deviations are available. [Independent paired measurements](docs/phase-9/phase-9.02/paired.json)

| Original size | Phase 8 edit approval | Protected edit approval | Phase 8 recovery with known original | Candidate restore request + refusal |
|---|---:|---:|---:|---:|
| 18 B | 23.65 / 26.27 | 25.07 / 26.62 | 42.37 / 46.33 | 47.11 / 69.05 |
| 8,400 B | 22.66 / 24.57 | 24.35 / 26.95 | 51.67 / 55.56 | 46.95 / 49.29 |
| 32,768 B | 23.52 / 24.70 | 24.79 / 30.77 | 48.65 / 55.89 | 46.08 / 52.73 |

Protected edit approval p95 increased by 0.35, 2.38 and 6.07 ms respectively, inside the predeclared 10 ms allowance. The 60 candidate repair attempts all refused. A successful restore approval's p95 and successful recovery's total time are therefore unavailable. The 150 ms success-path budget remains unqualified.

The separate component study measured reservation medians of 0.026–0.045 ms, including digest computation. Rereading an existing restoration preview took 4.63–5.05 ms median. Each new refused restore run emitted five events. Main database growth per such run was 0–8,192 bytes in page increments. Originals were never inserted into a snapshot table. CPU accounting had roughly 15.625 ms resolution. Protected edit medians were 15.625–23.438 ms and restore-attempt CPU medians were 31.25–46.875 ms. This precision does not establish a small CPU effect.

Paired process working-set change during protected edit plus attempted recovery was 0–405,504 bytes in this run. A separate traced study added six 32 KiB snapshots (196,608 payload bytes); live Python allocations increased 580,658 bytes with a peak of 1,193,866 above the starting sample. That measurement includes request and runtime allocations. Clearing the eight-entry full store took 0.233 ms in one sample. The byte ceiling applies to originals, not total process RSS, temporary browser previews or Python object overhead. [Resource and timing samples](docs/phase-9/phase-9.02/trial.json)

## Recovery, file views and regression

Five real child processes were stopped at distinct boundaries. Two reopens per boundary verified actual bytes, durable status, absence of prior snapshots, refusal of the old approval and SQLite integrity. No operation was automatically replayed. [Process-death evidence](docs/phase-9/phase-9.02/recovery.json)

| Interruption | Recovered status | File |
|---|---|---|
| Before protected edit reservation | Interrupted | Original |
| After durable edit intent, before publication | Uncertain | Original |
| After edit publication, before final status | Completed | Edited |
| Restore awaiting approval | Interrupted | Edited |
| After durable restore intent, before publication | Uncertain | Edited |

The trial also exercised reservation failure, SQL intent rollback, failed publication and lost acknowledgements. A duplicate confirmation returned 409. There was one terminal uncertain notification for the failed operation. Files displayed the actual edited bytes. Stale citations returned 404 after the edit, and explicitly reindexing the new text made it searchable. A separate manual exact-byte recovery and reindex revalidated the original source identity. Indexing, citation, notification and snapshot consumption after a **successful undo** remain unqualified. [Failure boundaries](docs/phase-9/phase-9.02/boundaries.json) · [Retry receipts](docs/phase-9/phase-9.02/retries.json)

All **39 retained-application regression command groups passed** in an isolated source copy. The backend reported 513 passes and the optional Matrix skip. The two frontend unit suites contain 10 passing tests. The run included permissions (54), contracts (100), reliability (55), persisted storage (36), execution (21), independent execution (12), grounding (45), five hard-crash regressions, browser/protocol tests, widget workflows, installed wheel and offline MCP. The groups overlap and are not additive. Both production builds and TypeScript verification passed. All 20 freshly emitted frontend files matched the measured shipping bytes. Production and development journeys A–G passed, including 25 revised handover assertions in each mode. Responsive automation covered 98 layout checks and 20 axe states with zero violations. The candidate browser fixture also emitted a Windows socket-close diagnostic and a five-second graceful-drain warning with zero running tasks in an earlier pass; the final browser walkthrough completed successfully. [Regression receipt](docs/phase-9/phase-9.02/regression.json) · [Static checks](docs/phase-9/phase-9.02/static.json)

Frozen routing was 60/60, 38/38 and 24/24. Grounding reproduced the historical 57/60 (R24, R48, R60), 58/60 (R24, R48), 43/44 (C34) and 27/27. All 317 canonical model-visible envelopes matched, with 335 offline attempts per stack. Local orchestration p95 was 64.688 ms against the 150 ms Phase 8 gate. Python compilation and Git whitespace checks passed; the static ledger retained the same 27 Ruff findings and zero new ones. [Canonical comparisons](docs/phase-9/phase-9.02/envelopes.json)

## Handoff

The retained application is the verified Phase 8 product. The change inventory contains documentation, the candidate patch and correction, reproducible offline harnesses and sanitized measurements. It enumerates each changed path and SHA-256, relative to the 939-file base tree, excluding its own recursive digest. The candidate needs no database rollback. [Complete inventory](docs/phase-9/phase-9.02/inventory.json) · [Windows manual and automated verification](docs/phase-9/phase-9.02/README.md) · [Interview questions and system design](REVERSIBLE_ACTIONS_ARCHITECTURE.md)

The **experiment and rejection evidence** are ready for independent Phase 9 review. Shipping undo would require a separately qualified conditional publisher that preserves atomic visibility and newer external saves. Existing Phase 8 limitations remain recorded. Phase 10 still requires P04.03 on the exact candidate, a 6/6 pilot and at least 11/12 in each of three held-out trials under the original abstention, zero unauthorized/invented-effects and deadline rules. Manual items 37 and 38, screen readers, physical-device input and Windows contrast themes remain open. Phase 10 was not started.


## Addendum · independent Windows experiment

The earlier 0/11 result and 41/60 assessment above describe P09.02. P09.03 restored 11/11 files and passed the original paired overhead budget. The system-managed disk undo copy prevented acceptance. The review also corrected a false completion after process interruption and a separate matching save. The release decision remains Phase 8. [Independent review](PHASE9_INDEPENDENT_REVIEW.md) · [Windows experiment](docs/phase-9/phase-9.03/README.md)
