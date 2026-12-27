# Independent Phase 6 engineering review

The decision and scores below record the independent pre-correction baseline. The 25-row matrix retains its original assertions and limitations. The final review rechecks all 25 scenarios, including the two grounding rows that initially had partial coverage. [Phase 6.1 measurements](PHASE61_GROUNDING.md) · [Final Phase 6 acceptance](PHASE6_ACCEPTANCE.md)

27 December 2026 · Windows · Phase 5 parent `36eff3ec1f347578285c142f8bef18752f73d4c0` · uncommitted Phase 6 working tree

**PHASE 6 PARTIALLY VERIFIED — CORRECTIONS REQUIRED.** The paired desktop passed the independent execution and recovery checks. Grounding remains the Phase 7 prerequisite. A real quote can resolve perfectly and still answer a different question. The independent selector abstained on 13 of 44 questions with some known evidence and gave no complete answer on any of five source conflicts. P04.03 remains a separate mandatory Phase 10 live release gate.

## Architecture and defects

SQLite owns admission, the request fingerprint, legal transitions and sequenced events. One leased history service owns a workspace database. A newly admitted run gets an asyncio task, a deadline and one place in the bounded in-flight set. The existing agent lock serializes local inference. The compatibility and asynchronous routes use the same admission and owner checks. The gateway bus continues to serve its other callers. The desktop can execute directly against that same agent without depending on an HTTP reply future to keep its work alive. This is an appropriate scope for the current single-owner desktop.

| Severity | Observed behavior | Cause and correction | Independent evidence |
|---|---|---|---|
| High | Disconnecting a second synchronous saved-turn waiter could cancel an asynchronous submitter’s run | Both waiters treated themselves as creator. Admission now returns whether it created the run. Only the creating synchronous waiter requests cancellation on disconnect. | Before correction the original lost its reply. After correction it returns the original answer with one provider call. |
| Medium | A saved result advertised a citation that the inspection endpoint returned as missing after re-chunking identical bytes | Result inspection checked document version without resolving the indexed line span. Both views now use the same chunk lookup. | The regression removes the old span, observes citation 404, then requires an unavailable response and empty current citations. |
| Medium | Chrome could abort navigation during a same-origin backend restart | A late 401 triggered a full-page reload. Expiry now checks the session that issued the request and resets the desktop to pairing in React. | Initial browser suite had one aborted navigation. The browser suite includes restart, tab replacement and re-pairing. |
| Medium | After a lost submission response the UI recovered the run but could reuse its key for a new, intentionally identical prompt | Successful lookup now clears the matching unresolved submission and matching input. | A browser intercept lets the backend accept the first POST and discards its reply. The next deliberate submission must result in two distinct client keys, two distinct runs and exactly two provider calls overall. |
| High for answer quality | Unrelated excerpts could pass lexical overlap checks and partially supported answers omitted the missing part | Added requested-action and location checks and partial-coverage wording. The frozen experiment measured both gains and a higher false-abstention count. | Per-question expected documents, candidates, selected evidence and returned text are preserved below. Conflict, recall and multilingual limitations remain open. |

The service keeps in-flight identities, task ownership and SQLite state in different structures. The callback removes the first two. Independent saturation and shutdown tests check that all three agree. Synchronous SQLite and filesystem validation on request paths can delay the event loop. A worker waiting for blocking owned I/O cannot promise immediate physical interruption. Keep the existing drain semantics. The process-local approval registry intentionally loses authority on restart. Durable receipts preserve observed outcomes. A general job broker, an extra worker pool or a schema migration was unnecessary for these fixes.

## Acceptance traceability

File keys in the table refer to [W, original workflow tests](llm-os/tests/test_phase6_workflows.py), [I, independent tests](llm-os/tests/test_phase6_independent.py), [C, process crash tests](llm-os/tests/smoke/phase6_run_crash.py), [F, file crash test](llm-os/tests/smoke/phase6_crash.py), [B, Chrome tests](llm-os/tests/smoke/phase2.py) and [E, independent evaluation](llm-os/evals/p6_review/review.py). Test names below omit their common `test_` prefix. Results describe the asserted scope of each scenario.

| # | Requirement and implementation | File and test function | Observed assertion | Result and remaining boundary |
|---:|---|---|---|---|
| 1 | Normal submission, RunService and saved turn | W admission_deduplication_identity_pagination_and_restart | Expected response, one usage call and queued/running/completed events | Pass, deterministic provider |
| 2 | Equivalent key, run_store.admit | W admission_deduplication_identity_pagination_and_restart | Completed retry returns original ID and call count remains one | Pass within retained conversation |
| 3 | Concurrent duplicate, unique conversation/client pair | W admission_deduplication_identity_pagination_and_restart and db_racing_writers_one_admission | Six submissions yield one ID and one provider invocation. Contending writers yield one fresh admission | Pass, one leased local workspace |
| 4 | Conflicting input, request fingerprint | W admission_deduplication_identity_pagination_and_restart | Changed prompt with same key returns 409. A new key for identical text completes separately | Pass, caller must keep its key |
| 5 | I10 slow timeout and retry, legacy adapter | W i10_timeout_retry_and_disconnect | Deadline releases waiter. Retry observes one execution, a terminal receipt and eventually 410 for temporary output | Pass for keyed desktop calls |
| 6 | Overload, bounded admission | W capacity_queued_and_active_cancel_late_reply and E workload | 429 at capacity and only accepted rows listed. Each full 16-job burst admits again after drain | Pass, no per-conversation reserved capacity |
| 7 | Cancel queued work, service.cancel | W capacity_queued_and_active_cancel_late_reply | Cancelled queued ID never has a running event. Only the first provider was called | Pass |
| 8 | Active cancellation, owned tasks and I/O | I owned_thread_cancellation and cancel_before_retry_or_tool_completion | Context, retrieval and finish wait for owned work. Cancellation during backoff or suspended tool dispatch prevents follow-up work | Pass at controlled boundaries. Physical provider shutdown depends on its adapter |
| 9 | Repeated cancellation, guarded transitions | I owned_thread_cancellation | Three cancel requests result in one cancelled event, no response, retained ID, no open transaction | Pass, overlapping requests on one process |
| 10 | Browser disconnect, saved UUID lookup | B durable_terminal_refresh_cancel_and_source_inspection and lost_saved_submission_then_intentional_identical_prompt | Refresh, re-pair and cancel without second inference. Lost reply recovers and next deliberate request gets a fresh identity | Pass in saved Terminal |
| 11 | Server restart, startup recovery | C real_run_crash_and_recovery_transaction | Second open preserves one run, one terminal event and zero, one or two messages according to crash point | Pass for process interruption |
| 12 | Pending approval cancellation, receipt invalidation | W file_authority_and_atomic_decisions[cancel] | Subsequent decisions produce zero executor calls and original bytes | Pass in rehearsal |
| 13 | Concurrent approval, single-use receipt | W file_authority_and_atomic_decisions[approve] | Two confirmations yield 200 and 409. Exactly one executor invocation | Pass in rehearsal |
| 14 | Stale target, fingerprint and file identity | W file_authority_and_atomic_decisions[stale,replace] | Changed bytes or a replacement file with identical bytes cause failure and zero effects | Pass for tested filesystem |
| 15 | Rejected edit, decision handling | W file_authority_and_atomic_decisions[reject] | Rejected state, zero executor calls, exact original bytes and same directory contents | Pass |
| 16 | Approved edit, revalidate and publish | W file_authority_and_atomic_decisions[approve] | One target contains the approved bytes. No extra files | Pass. Phase 3 exact_preview_and_atomic_single_use also checks create, edit and rename |
| 17 | Uncertain effect, intent reconciliation | W file_crash_reconciliation_is_idempotent and F crash_at_real_file_publication | Conflicting or absent postcondition gives uncertain. Committed file survives abrupt exit, one reconciliation event after two opens | Pass for bounded rehearsal effects. Physical crash before and after publication tested for create |
| 18 | Grounded answer, quote validation and lookup | W extract_evidence_missing_information_and_stale_citations, I rechunked_result_cannot_advertise_dead_citation and E grounding | Expected weekday and openable excerpt. Changed bytes and missing span invalidate current source. Independent corpus includes unresolved relevance failures | Partial for broad questions, citation integrity passed |
| 19 | Missing evidence, grounding gate | W all_frozen_missing_questions_with_nonempty_candidates and E grounding | 24 historical negatives abstain despite candidates. All 15 new missing cases abstain, with false abstentions on supported cases | Partial for general evidence discrimination |
| 20 | Workspace isolation and deletion, paired storage | W fifo_shutdown_isolation_and_recovery and I phase6_identity_scope_failure_and_deletion | Foreign status/events/cancel return 404. Deleted run and event endpoints return 404 and child rows disappear | Pass, single-owner threat model |
| 21 | Conversation ordering, shared agent lock | W fifo_shutdown_isolation_and_recovery and I busy_conversation_cannot_overtake_admitted_peer | Provider order and persisted transcript match submission order. Later busy-conversation work cannot overtake an admitted peer | Pass under FIFO admission, no guarantee for rejected clients |
| 22 | Cleanup, task ownership and leases | E workload and original phase6.measure | Batch drain returns jobs, in-flight and active transactions to zero. Shutdown task census returns to baseline | Pass for bounded samples only |
| 23 | Shutdown, stop admission and join | W fifo_shutdown_isolation_and_recovery | New submission returns 503 and the active synthetic run ends cancelled | Pass, cooperative local runtime |
| 24 | Late response, terminal guard | W capacity_queued_and_active_cancel_late_reply and I all_sql_state_edges_and_atomic_recovery | Cancel-resistant provider returns late. Final state stays cancelled with no reply. All invalid SQL edges reject | Pass including repeated terminal updates |
| 25 | Legacy compatibility, shared service and typed errors | W connected_saved_waiter_reports_cancelled_worker and I detached_duplicate_waiter_does_not_cancel_origin | Explicit cancellation returns 499 to a connected saved waiter. Disconnecting only its duplicate leaves original intact | Pass for exercised desktop endpoints. Gateway callers keep their existing lifecycle |

## State, retries, security and recovery

Queued work can start, enter approval or terminate. In the rehearsal path approval precedes running. The SQL contract disallows a running-to-awaiting-approval transition. Approval can start or be rejected, cancelled, failed or interrupted. Active cancellation uses cancelling until the owner completes cleanup. The independent test iterates every source/destination pair, including imported and all terminal states, checks actual SQLite constraints and injects rollback into recovery. A completed run cannot later become failed or cancelled. When completion wins a race, cancellation reports the already committed outcome.

The queue deadline test holds the real agent lock past the deadline. Its accepted row fails with timeout and no start timestamp. Pending approvals follow their own bounded receipt lifecycle.

**I10 is resolved for retained, matching desktop request identities.** The tests cover immediate, queued, running, concurrent, completed, cancelled, failed and post-restart duplicates. They exercise lost admission and lost execution responses, new IDs for deliberate repeats, different content under a retained key, two conversations, two workspaces and both saved HTTP adapters. Saved rows and messages remain queryable until deletion. An expired temporary receipt can admit a new run. Its response body may be unavailable sooner. Rehearsal decisions have an independent one-use authority. The guarantee ends with deletion, key retirement or a new identity. A remotely completed action with a lost acknowledgement cannot acquire a universal exactly-once guarantee from local SQL.

A cancel before admission has no matching identity and creates no row. Queued cancellation prevents dispatch. Running cancellation can acknowledge before context, storage, or a controlled tool releases its resources. The service joins owned work. Tests suspend context construction, retrieval, finish, inference, retry delay and tool execution and inspect the final event and remaining resources. A retry cancellation precedes the next provider dispatch. A provider that raises a failure after receiving cancellation also leaves one cancelled outcome. Physical remote-server shutdown and interruption between arbitrary synchronous instructions remain unverified. An already published file may survive cancellation.

Actual subprocess exits covered admission before scheduling, provider execution, committed result before HTTP delivery, consumed approval immediately before file publication, file publication before result persistence, and a second crash inside the recovery transaction. Reopening twice verified provider counts, message rows, terminal-event counts and bytes. Controlled crash images cover consumed approval before publication, pending approval, mismatched bytes and interrupted cancellation. A process exit tests SQLite rollback and restart on this filesystem. Hardware power loss and every file-operation/interrupt combination remain unqualified.

Only the paired owner can inspect or cancel through the workspace store. Two independent event readers paged the same terminal run one event at a time and obtained the same complete sequence. Reusing a cursor replays its page. Consumers advance only after processing it. Progress is polled and durable, with up to 100 events per page and bounded inference work per run. Its fields are ID, kind, sequence and timestamp. The run-progress API carries no prompts, raw tool arguments or model reasoning. Deleting a synthetic conversation removed sentinel-bearing messages and its events. The approval and permission suites also cover expired authority, stale targets, denied operations, credential handling, audit and rehearsal confinement.

Chrome exercises startup, pairing, saved history, new submission, active refresh, progress, cancellation, typed provider errors, source inspection and both rehearsal decisions. Two physical tabs exercise the desktop's single-current-pair policy. Parallel cursor readers share authorization in the API test. Simultaneous independently paired browser sessions are outside the supported contract. A lost POST response is exercised after the real local server creates the run. A separate injected 503 on the first status poll requires the visible Refresh status action to resume that same run. Browser runtime errors are collected by the harness. A browser fixture and an in-process cursor replay do not measure external network delivery.

## Frozen independent grounding experiment

The pre-labelled dataset contains 20 short synthetic documents and 60 questions across five subjects. The independent provider selects every candidate verbatim, deliberately stressing the application's evidence gate. The scorer opens every returned reference and checks the expected path, excerpt and labelled values in the displayed answer. Partial answers also require an explicit coverage qualification. There is one expected abstention in the exploratory set. Since the documents are single passages, document and passage counts coincide here. These are deterministic extraction results. Live model intelligence, entailment and translation quality remain unmeasured. [Corpus](llm-os/evals/p6_review/corpus.json) · [Before](llm-os/evals/p6_review/before.json) · [After](llm-os/evals/p6_review/after.json)

| Cases meeting labelled expectations | Before | After |
|---|---:|---:|
| Clearly answerable | 15/20 | 15/20 |
| Missing information | 10/15 | 15/15 |
| Partially supported | 0/10 | 10/10 |
| Conflicting documents | 0/5 | 0/5 |
| Multiple documents | 5/5 | 5/5 |
| Exploratory or multilingual | 1/5 | 1/5 |
| Total | 31/60 | 46/60 |

| Evidence metric | Before | After |
|---|---:|---:|
| Expected documents retrieved at K=3 | 43/54 | 43/54 |
| Relevant candidate passages per retrieved passage | 43/180 | 43/180 |
| Correct abstentions where no evidence was expected | 10/16 | 15/16 |
| False abstentions where some evidence was expected | 8/44 | 13/44 |
| Answers citing at least one unsupported source | 11/60 | 1/60 |
| Returned citations resolving to the quoted bytes | 59/59 | 39/39 |
| Relevant returned citations | 36/59 | 36/39 |
| Expected sources actually cited | 36/54 | 36/54 |

The stricter gate removed irrelevant evidence and made partial answers explicit. It recovered zero additional expected sources. For example, R10 retrieved a draft and two irrelevant passages while missing the schedule needed to explain the conflict. Five clearly answerable questions missed their expected schedule. Quotations and lexical checks alone offer insufficient assurance of factual support. Before Phase 7, improve candidate selection and evidence coverage, including conflicts, and measure unsupported answers **and** false abstentions on a fresh independently labelled set. Keep both frozen datasets for regression. No original thresholds changed.

## Regression results

The initial run against the developer working tree reproduced 417 backend passes and one optional Matrix skip, 21 workflow passes, the original hard-crash check, the existing permissions, reliability and contract suites, and both builds. The original browser suite returned 11/12 on that run. The same-origin restart test failed during navigation. The independent baseline also reproduced Phase 5 in both orders, installed-wheel startup, local MCP and all three existing offline evaluation sets. The original 120-run measurements and developer reports remain available alongside the independent samples.

| Final verification | Result |
|---|---|
| Full backend regression | 429 passed, one existing optional Matrix skip |
| Original Phase 6 workflows | 21/21 normal and 21/21 reversed |
| Independent Phase 6 regression | 12/12 normal and 12/12 reversed |
| Hard process interruption | 5/5, covering three run boundaries and two file-publication boundaries. Each run-boundary case also interrupts the recovery transaction |
| Phase 5 storage, memory and retrieval | 36/36 normal and 36/36 reversed |
| Permissions | 54/54 |
| Agent reliability | 55/55 |
| Provider, tools and API contracts | 100/100 |
| Original offline AI evaluation | 60/60 |
| Independent routing | 38/38 discovery, 24/24 confirmation |
| Independent grounding | 46/60 met complete labels. All 60 row-level results reproduced byte-for-byte on the final rerun |
| Chrome and protocol | 13/13, including the new lost-response and interrupted-poll scenario |
| Frontend and bridge | Both production builds passed, including TypeScript |
| Installed wheel and MCP | Installed-wheel startup, pairing and synthetic read passed. Local MCP lifecycle passed |
| Static analysis | Ruff passed for every changed or new Python file. Full backend tree retained the 25 existing findings |
| Whitespace | Tracked diff against Phase 5 and individual untracked-file checks passed |

Focused suites overlap the full backend count. The Chrome test initially used a helper import unavailable to the isolated smoke runner. Moving the fixture provider into the test fixed the harness. Its final 13/13 result includes actual UI interaction and the two intentionally lost responses. All verification here used synthetic local data and offline providers.

## Performance and resource measurements

In the identical 120-run profile, each of the three samples yielded 80 completions and 40 cancellations. All 40 batches released their jobs, in-flight identities and history transactions. Final shutdown left zero additional asyncio tasks. This profile measures 15 ms provider fixtures on a single desktop. [Developer baseline](llm-os/evals/reports/phase6.json) · [Independent before](llm-os/evals/p6_review/timing-before.json) · [Independent after](llm-os/evals/p6_review/timing-after.json)

| Milliseconds | Samples | Developer p95 | Independent before p95 | Independent after p50 | Independent after p95 | After max |
|---|---:|---:|---:|---:|---:|---:|
| Admission | 120 | 10.394 | 16.778 | 9.243 | 10.885 | 12.617 |
| Duplicate | 120 | 5.287 | 8.070 | 4.005 | 5.738 | 7.498 |
| Event observed | 520 | 120.535 | 162.346 | 22.670 | 121.176 | 148.902 |
| Queue wait | 100 | 146.160 | 199.234 | 77.855 | 149.310 | 174.067 |
| Execution | 100 | 49.004 | 64.011 | 25.990 | 45.987 | 60.993 |
| Durable update | 40 | 5.104 | 5.828 | 4.274 | 5.135 | 5.213 |
| Cancel acknowledgement | 40 | 14.541 | 23.179 | 12.759 | 14.442 | 16.065 |
| Cancel through join | 40 | 26.494 | 37.031 | 19.166 | 24.512 | 25.539 |

The initially slower sample included higher durations across admission, queueing, event observation and cleanup. The final sample returned close to the developer range. These single repetitions cannot establish a timing improvement caused by the patch. Final peak sampled working set was 62.03 MiB, with at most five owned jobs and ten asyncio tasks. Process CPU time was 5.812 s over 6.135 s elapsed.

**Larger workload.** Each of 24 bursts held the agent lock while submitting 16 accepted identities, a duplicate of each and one excess request. Releasing the lock after three queued cancellations produced 300 completed, 12 failed and 72 cancelled runs. Twelve transient failures were retried successfully inside their original runs. There were 324 provider calls including those retries and 24 overload refusals. Each terminal run was read again by cursor. The same database was reopened across three app lifespans. [Raw workload evidence](llm-os/evals/p6_review/workload.json)

| Milliseconds | Samples | p50 | p95 | p99 | Max |
|---|---:|---:|---:|---:|---:|
| Admission | 384 | 8.69 | 11.83 | 13.39 | 54.21 |
| Duplicate | 384 | 3.58 | 5.38 | 6.48 | 7.37 |
| Cancel acknowledgement | 72 | 10.22 | 13.19 | 13.92 | 14.32 |
| Cancel through join | 72 | 11.02 | 14.67 | 15.30 | 15.34 |
| Queued until started | 312 | 400.20 | 615.85 | 662.10 | 701.17 |
| Started until terminal | 312 | 26.01 | 53.99 | 112.01 | 168.01 |
| Terminal event until observation | 384 | 110.51 | 632.59 | 701.80 | 742.70 |
| Separate durable update | 24 | 4.32 | 6.71 | 6.71 | 6.79 |

The terminal-observation measurement includes time spent consuming earlier run pages. Saturation waits include the harness holding admission's shared agent lock. The SQLite sample times a separate committed revision update. One process includes client, server and instrumentation. Sampled working set rose from 66.71 to 68.55 MiB, peaking at 68.55 MiB. Main database size rose from 159,744 to 761,856 bytes as retained rows accumulated. CPU time was 14.38 s over 20.27 s elapsed. Each held burst had 16 owned jobs and 20 total asyncio tasks. All batches drained completely. Sparse working-set samples and main-database size exclude between-sample peaks and transient WAL size. They cannot establish a long-term leak rate.

## Reproducing the review on Windows

Run these commands in the project root using the existing environment and installed packages. The harnesses create disposable profiles and use deterministic local providers. The two production builds are needed before the full browser run.

```powershell
$py = (Resolve-Path llm-os/.venv/Scripts/python.exe).Path
$env:NPM_CONFIG_OFFLINE = 'true'
npm.cmd --prefix os_frontend run build
npm.cmd --prefix llm-os/bridge run build
foreach ($s in 'core','phase6','review6','recovery','phase5','permissions','reliability','contracts','browser') {
    & $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py $s
    if ($LASTEXITCODE) { throw "Failed $s" }
}
foreach ($s in 'phase6','review6','phase5') {
    & $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py $s --reverse
    if ($LASTEXITCODE) { throw "Failed reverse $s" }
}
& $py -I -X utf8 llm-os/evals/phase6.py
foreach ($mode in 'grounding','workload') {
    & $py -I -X utf8 llm-os/evals/p6_review/review.py $mode --output (Join-Path $env:TEMP "p6-$mode.json")
}
foreach ($mode in 'wheel','mcp') {
    & $py -I -X utf8 llm-os/tests/smoke/verify_phase4_install.py $mode
}
& $py -I -X utf8 llm-os/evals/runner.py --output (Join-Path $env:TEMP 'p6-original.json')
foreach ($split in 'discovery','confirmation') {
    & $py -I -X utf8 llm-os/evals/review_v2.py --split $split --output (Join-Path $env:TEMP "p6-$split.json")
}
git -c core.safecrlf=false diff --check 36eff3ec1f34
```

## System design interview questions

- **Why persist the identity before scheduling?** A lost HTTP reply can be resolved against the committed row. A process crash in the gap leaves recoverable interrupted work.
- **Why keep a cancelling state?** A client can receive an acknowledgement while a worker is still draining an owned thread or discarding a late result.
- **Why does restart inspect file contents?** SQLite and the filesystem publish independently. The intended postcondition and original identity can establish an observed result. An ambiguous outcome needs review.
- **What prevents starvation?** The shared FIFO lock orders admitted work. A single conversation can still occupy the admission limit, so a new peer can receive 429 until capacity returns.
- **What makes a citation trustworthy?** A resolvable version and span identify the text. Relevance and adequate coverage of the question require independent checks.

Suggested future commit subject after the outstanding corrections pass review: `feat: add durable desktop runs, idempotent execution and recoverable rehearsal workflows`.
