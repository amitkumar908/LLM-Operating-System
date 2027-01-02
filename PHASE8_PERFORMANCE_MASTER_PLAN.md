# Phase 8 performance engineering plan

**Scope.** The owner authorized planning and the 8.01 offline audit on Phase 7 commit `352747780fe7b05505c665f729536e5b795ddc22`, followed by the isolated 8.02 startup experiment and the 8.03 frontend investigation. Later subdivisions require separate authorization. The reference machine is the owner's 8-core, 16-thread Windows laptop with 16 GiB installed. The audit verified about 2.51 GiB available at preflight. Run one browser workload at a time and use disposable data. [Measured baseline](PERFORMANCE_BASELINE.md) · [8.01 acceptance record](docs/performance/phase-8.01/ACCEPTANCE.md) · [8.02 experiment](docs/performance/phase-8.02/README.md) · [8.03 frontend results](docs/performance/phase-8.03/README.md)

## Original obligations and subdivision names

The three **P08** identifiers in the project master plan retain their meaning. The ten **8.xx** subdivisions below are work packages, so, for example, the original P08.02 concurrency requirement spans several subdivisions. The existing section 15 fixture and section 27 gates govern comparisons. [Project master plan](PROJECT_MASTER_PLAN.md#27-performance-optimization-strategy)

| Original requirement | Coverage and exit condition |
|---|---|
| P08.01 bounded metrics, fixed fixture and approved live workload | 8.01 records the laptop, offline fixtures, stage times, calls, bytes, CPU and memory. 8.09/8.10 retain a separate live replay **only if authorized**. No model was loaded for 8.01. |
| P08.02 page expensive reads, offload proven blocking calls, verify bounds under concurrency | 8.03–8.09 compare affected paths before changing implementation. Retain byte/row limits, cancellation, policy and workspace checks on the actual executing thread. Recheck two conversations and queue capacity. |
| P08.03 graceful shutdown and restart with work in flight, publish before/after results | 8.06 and 8.10 cover cancellation, late provider responses, open leases, durable receipts and restart. The Phase 7 Windows drain regression remains required. |

## Measurement decisions

A user waits for the slowest dependent step. A 3 ms database lookup can be followed by a debounce, a network round trip and several frames of layout. Improving the lookup may have almost no visible effect. Conversely, reducing safe checks around file reads could improve a microbenchmark and allow a stale source to be cited. Favor verified improvements in the whole interaction. The design already bounds transcript pages, loads several views on demand, keeps one owner and serializes model turns.

Use nearest-rank p95 and median, the same dataset, endpoint, visible result and cache state. Alternate candidate and baseline order. Keep raw stage readings separate when spans overlap. Compare at least 20 fresh starts per important startup condition and at least 30 sequential requests for the orchestration gate. Keep host pressure and browser launch conditions in the report. A repeatable difference larger than run-to-run variation merits a change when it helps an actual workflow.

## Implementation packages

### 8.01 · Repeatable performance audit

**Objective and evidence.** Establish the cost of starting, using and closing the current system. Previous cold paint was 438/458 ms despite approximately 25 ms warm readiness. A single 14.02 s notification was insufficient to describe delivery.

**Method and decision.** Exercise production code from external fixtures, isolate all files and network traffic, compare plain HTML with the real paired desktop, and keep aggregate traces. Reuse the Phase 5–7 samplers. Permanent application telemetry would change the baseline and collect more data.

**Files and dependencies.** `docs/performance/phase-8.01`, the Phase 7 audit harness and the installed locked Python/Node/Chrome tools.

**Benefit/cost.** A repeatable diagnosis at the cost of fixture time and measurement overhead.

**Acceptance and regression.** The 40-row ledger, machine-readable evidence, production builds and full backend baseline.

**Rollback/status.** Remove the benchmark-only additions to revert instrumentation. Offline audit executed.

### 8.02 · Startup

**Problem/objective.** Distinguish avoidable import and initial-shell work from fresh Chrome presentation delay. Cold control paint can be slower than the actual app. The configured backend also imports a sizable Python dependency graph.

**Proposal.** Profile exclusive import times in the real CLI and trace from navigation through the first useful paired action. Select one removable or deferrable cost only after attribution. Alternatives include deferring a confirmed optional integration, splitting an initial shell dependency or keeping the current entry. Avoid moving a delay from startup into the first action unnoticed.

**Files/dependencies.** `nanobot/server.py`, `nanobot/api/application.py`, `lifecycle.py`, frontend `main.tsx`, `App.tsx`, `AppShell.tsx`, Vite entry and 8.01 harness (backend paths under `llm-os`).

**Benefit/trade-off.** Faster usable startup versus delayed first-use errors.

**Accept/test.** Interleaved fresh and warm comparisons covering the same pairing form, first authenticated result, zero authority before pairing, equivalent startup/shutdown failure behavior and no worsened warm p95. Keep the 250 ms paint investigation trigger.

**Rollback/status, 1 January 2027.** The owner authorized the isolated startup experiment. Moving the OpenAI-compatible adapter import past provider validation reduced launch through paired health by 1.14 s on the default configured selection. First provider activation then cost another 1.12 s, blocked the live event loop and changed how a broken SDK appeared in health. The candidate was rejected. The historical audit and the two experimental series have separate receipts. [Experiment and rollback](docs/performance/phase-8.02/README.md) · [Acceptance ledger](docs/performance/phase-8.02/ACCEPTANCE.md)

### 8.03 · Rendering and bundles

**Objective/evidence.** Find expensive visible commits and split only assets on the critical path. React DOM dominates pre-minification module attribution. Views already use dynamic imports. Profiled shell work includes its children.

**Proposal.** Compare a route boundary or a narrower store selector with the base build. Consider memoization only where unchanged props and repeated costly renders coincide. Consider virtualization only if loading additional transcript pages demonstrably harms interaction.

**Alternative.** Retain the existing bounded lists.

**Files/dependencies.** `os_frontend/src/components/{AppShell,WindowManager,Window}.tsx`, `apps/SavedRuns.tsx`, `stores/windowStore.ts`, scoped CSS and 8.02 traces.

**Benefit/trade-off.** Less main-thread work against more chunk requests, focus complexity and stale props.

**Accept/test.** Compare compressed bytes, user action through visible result, commits, keyboard focus, zoom, draft retention and source navigation.

**Experiment, 1 January 2027.** The owner authorized 8.03 after accepting the rejected SDK candidate and restored runtime. The Files module transferred in 5.5 ms, then waited for the shared fallback before its directory request could begin. A local on-demand boundary cut the median time to the first usable file row from 368–369 ms to 71–76 ms. All 50 acceptance items passed and the boundary was retained. Restore the previous lazy FileViewer imports in AppShell and Window and remove FilesOnDemand to reverse this change. The one-shot CLI interactive terminal library remains a future startup opportunity. [Experiment and verification](docs/performance/phase-8.03/README.md) · [Acceptance ledger](docs/performance/phase-8.03/ACCEPTANCE.md)

### 8.04 · API and execution

**Objective/evidence.** Preserve responsive cancellation and admission under load. Current 30-read orchestration and fixture cancellation p95 are well inside the existing budgets. Queue wait can exceed the simulated generation interval.

**Proposal.** Measure same-request wall time, DB time, event-loop lateness and worker ownership before offloading a synchronous path. Keep a bounded handoff and revalidate authority at execution.

**Alternatives.** Keep inline short work or use a bounded worker. Additional inference concurrency needs separate justification.

**Files/dependencies.** `api/run_service.py`, `runs.py`, `workspace.py`, `agent/inference.py`, P06 workload.

**Benefit/trade-off.** Better tail latency versus cancellation races and extra scheduling.

**Accept/test.** Orchestration p95 below 150 ms and cancellation acknowledgment under one second on the agreed fixture, no duplicate effects and no growing task count after 100 completed runs.

**Rollback/status.** Revert the offload independently, retain counters. Conditional.

### 8.05 · SQLite

**Objective/evidence.** Protect fast paged reads as histories grow. The latest 50 messages remain bounded at 10,000. Unicode memory search counts and then searches the visible candidate set again. Sorting can need a temporary B-tree.

**Proposal.** Profile real search mix, sorting and count/page work with 10,000 memories and mixed writers before proposing query changes. Compare retaining exact totals against user-approved changes to paging semantics. Verify query plans and logical row equivalence including links, expiry and Unicode casefold.

**Files/dependencies.** `session/{storage,memory_manager,run_store}.py`, `api/owner_history.py`.

**Benefit/trade-off.** Reducing busy periods can help readers. Any extra index costs write time, storage and migrations.

**Accept/test.** Same results, ordering, transaction isolation and restore behavior, with measurable p95 improvement for the targeted mix with unchanged writer and task-page budgets.

**Rollback/status.** Restore the query. Test reversible migration on a private copy if a schema change ever becomes necessary. Conditional.

### 8.06 · RAM and lifecycle

**Objective/evidence.** Distinguish growing retained objects from warm caches. DOM/listener counts and owned jobs stayed bounded. Post-GC heap still moved between cycles 50 and 100.

**Proposal.** Extend same-view post-GC observations and collect owner-specific heap snapshots only if growth continues. Inspect aborts, timers, subprocess exit and SQLite lease release across shutdown and owner change.

**Alternative.** Retain current lifetimes when growth levels off.

**Files/dependencies.** `useSavedRun.ts`, `AppShell.tsx`, `api/lifecycle.py`, `session/storage.py`, Phase 7 shutdown regression.

**Benefit/trade-off.** Less long-session pressure versus premature eviction of drafts or receipts.

**Accept/test.** No post-shutdown jobs, live subscriptions or lease. Check retry, pending approval, slow work, hard restart and duplicate dispatch.

**Rollback/status.** Restore one ownership boundary and rerun the lifecycle sampler. Monitoring proposed.

### 8.07 · Notifications and idle activity

**Objective/evidence.** Shorten delivery where it matters while retaining a low idle cost. Visible notices currently arrive through a 15-second readiness heartbeat. A run's terminal state can already be known by its active watcher.

**Proposal.** First compare deduplicated reuse of terminal events already observed in the foreground. Keep the cursor feed as catch-up after reconnect. Measure blind background completions separately. Trial adaptive polling only if that remaining latency warrants more wakeups.

**Alternatives.** Existing polling, long polling, SSE or WebSockets are compared in the baseline.

**Files/dependencies.** `AppShell.tsx`, `notices.ts`, `useSavedRun.ts`, `api/desktop_notices.py`, single-owner authentication and event IDs.

**Benefit/trade-off.** Earlier visible completion versus duplicates, information leakage after rotation and battery use.

**Accept/test.** Faster matched foreground terminal notices, one row per event, no additional idle polling. Exercise hidden tab, deletion, expiry and reconnect.

**Rollback/status.** Restore feed-only delivery. Proposed.

### 8.08 · Indexing and retrieval

**Objective/evidence.** Separate expensive batched indexing from warm retrieval at the supported workspace cap. The 500-document fixture spans four separate scopes.

**Proposal.** Break build time into workspace checks, parsing, FTS writes and commit. Evaluate incremental refresh of changed files first. Maintain content version validation before answering.

**Alternative.** Retain lexical FTS5 and existing batches when lookup remains fast.

**Files/dependencies.** `session/{retrieval,grounding}.py`, `api/library.py`, File Explorer and P06 frozen scores.

**Benefit/trade-off.** Less index wall time versus stale results and larger write transactions.

**Accept/test.** Same passage IDs, ranking, stale-source behavior and frozen quality. Compare full rebuild and single-file update independently and check event-loop tails.

**Rollback/status.** Revert only the changed indexing path. Conditional.

### 8.09 · Context and inference efficiency

**Objective/evidence.** Reduce unnecessary context or model calls without losing evidence. Current timing isolates routing, fit, retry wait and synthetic dispatch. Historical local model load alone took seconds.

**Proposal.** Compare prompt sizes, schema selection, context construction and retries on the frozen fixture. Require a separately authorized live workload before making a real token, time or memory claim. Keep serialized inference, model identity and budgets.

**Alternative.** Keep current selector and bounded history.

**Files/dependencies.** `session/continuity.py`, `agent/{inference,tool_router}.py`, provider contracts and evaluation datasets.

**Benefit/trade-off.** Less repeated prefill versus incomplete source evidence.

**Accept/test.** Preserve permission, negation, abstention, citation version and existing frozen results. Compare actual model usage only when reported.

**Rollback/status.** Restore selection and replay frozen scorers. Deferred pending evidence and authorization.

### 8.10 · Integrated verification

**Objective/evidence.** Prove that a targeted speedup survives the complete desktop, owner handover, in-flight cancellation and restart on this laptop. Isolated stage gains can move costs elsewhere.

**Proposal.** Compare exact base/candidate revisions using the same scripts, 100-cycle samplers, two conversations, slow fixture, overload and graceful/hard shutdown. Publish both successes and regressions.

**Alternative.** Omit a proposed optimization that has no reproducible end-user gain.

**Files/dependencies.** Audit harness, `verify_phase3.py`, production and Vite journeys, release checklist and completed candidate subdivisions.

**Benefit/trade-off.** Confidence at the cost of a longer verification run.

**Accept/test.** Section 27 gates, quality and security suites, resource cleanup, before/after p50/p95/bytes/CPU/RSS and human gates still visible.

**Rollback/status.** Revert independent changes in reverse dependency order and retain measurements. The integrated offline disposition and independent public-checkpoint checks are recorded in the [60-item ledger](docs/performance/phase-8.10/ACCEPTANCE.md).

## Decision sequence

Review startup attribution first. Treat notification latency as a separate product decision. Address indexing or large-memory search only for a demonstrated target workload. Leave the existing serialized agent, paged transcript and working task indexes alone unless new measurements justify touching them. Phase 7.13 items 37/38, physical touch, native software keyboard, Windows contrast theme, the 27 inherited Ruff findings and Phase 10 P04.03 retain their original status.


### Original Phase 8.02 proposal from the 8.01 review

Measure cold launch of the real configured CLI to authenticated readiness, then measure first use of each integration considered for deferral. Use disposable configuration and the existing fixture provider. Compare one dependency boundary per change against the Phase 7 build in alternating order. Capture at least 20 cold starts in each arm. Check median, p95, the first valid file result, invalid configuration errors, revocation and shutdown. A proposed import deferral should reduce end-to-end startup beyond baseline variation without moving the same delay or a configuration failure into normal interaction. If the expensive imports are all required or the user wait does not improve, retain the current entry point and publish the negative result. This is a proposal for separate authorization.

**Release dependencies.** P04.03 remains mandatory on the exact Phase 10 release candidate under the original 6/6 pilot, at least 11/12 on each of three trials, correct missing-owner abstention, zero invented file contents or unauthorized effects and every task within deadline. Accessibility items 7.13 #37/#38 still require actual Narrator or NVDA output. The outstanding physical touch, native software keyboard and Windows contrast-theme checks remain human qualification work. [Independent checkpoint review](PHASE7_INDEPENDENT_REVIEW.md)

## Qualification update · 1 January 2027

The owner authorized 8.04–8.06 together. 8.04 retained validated-directory projection after slicing and passed the original execution and cancellation gates. 8.05 retained exact-total inference only on provably short pages, with paired writer and task controls. 8.06 verified lifecycle ownership through 1,000 cycles and retained the current cleanup behavior. Each subdivision has 30 evaluated items and a separate master-plan gate. See the individual ledgers and combined report for measured limits. Next proposed scope is 8.07. [Combined report](PHASE8_BACKEND_DATABASE_RESOURCE_REPORT.md)

## 8.07–8.09 disposition · 2 January 2027

| Phase | Retained implementation | Gate evidence |
|---|---|---|
| 8.07 | Request the existing owner-scoped feed when an already-visible watcher observes a new terminal sequence. | Faster matched foreground delivery, one row per event, guarded follow-up on a stale response and unchanged idle polling. [Ledger](docs/performance/phase-8.07/ACCEPTANCE.md) |
| 8.08 | Reduce string construction while splitting dense selected documents for incremental indexing. | Matched passage boundaries, full frozen ranking parity, scoped 10–1,000-document timings, stale/deleted-source checks and event-loop tails. [Ledger](docs/performance/phase-8.08/ACCEPTANCE.md) |
| 8.09 | Reuse the exact byte estimate when successive complete turns must be discarded. | Identical budget boundaries and envelopes, preserved frozen outcomes and deterministic execution gate. [Ledger](docs/performance/phase-8.09/ACCEPTANCE.md) |

The earlier conditional proposals above record their original rationale. These dispositions apply to the authorized offline workloads. Phase 8.10 awaits separate authorization. The Phase 10 P04.03 live gate and physical accessibility checks remain pending. [Batch report](PHASE8_AI_RETRIEVAL_NOTIFICATION_REPORT.md)

## Integrated review disposition

The owner authorized 8.10 on 2 January 2027. The pre-implementation checklist adds the 60 integrated gates to Section 27. Results compare the complete Phase 7 tree with the Phase 8 tree and independently replay the retained algorithms. The three failed 8.02 experiment checks remain failed. [Numbered gate decisions](docs/performance/phase-8.10/ACCEPTANCE.md) · [Evidence and rollback](PHASE8_COMPLETION_REPORT.md)
