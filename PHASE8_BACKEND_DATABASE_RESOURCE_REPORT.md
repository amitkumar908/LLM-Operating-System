# Phase 8.04–8.06 · Backend, database and resource qualification

The accepted Files UI loads on demand. This batch follows the same user action into the API, then tests a separate SQLite search path and the lifetime of the resources used by a long-running desktop. All workloads use disposable synthetic data and deterministic local providers. The source checkpoint is `352747780fe7b05505c665f729536e5b795ddc22`. Results are specific to this Windows host.

## Retention decisions

| Phase | Change and evidence | Cost, risk and rollback |
|---|---|---|
| 8.04 | Retain name sorting before display projection for flat, unfiltered Files pages. Two 1,000-member series saved 72.774 and 72.849 ms median (60.6% and 55.3%). A separate 192-case comparison covers nested paths, empty directories, offsets, descending order, filters, regular files and Unicode names. | The bounded metadata list still holds every checked member. Directory traversal and stat calls still cost time. Revert the branch in `api/workspace.py` independently. |
| 8.05 | Retain exact-total inference on short memory pages. At 10,000 rows the missing-term p95 saved 18.086 ms (42.9%), the single-hit p95 saved 10.977 ms (28.2%) and the short last page saved 18.351 ms (26.8%). | A wrong empty-page inference could disclose an incorrect count. Full pages and empty pages beyond the first run the original count in the same snapshot. No additional index writes, disk allocation or migration. Rollback restores the count-first order in `session/memory_manager.py`. |

The common production memory cap is 128 visible records. The 10,000-record fixture stresses existing imported or synthetic data paths. The observed high-scale improvement does not imply a corresponding reduction in ordinary UI search latency. Other controls include the 150 ms offline execution gate, warm TCP transport, 5,000 historical tasks and 50,000 messages. Queue waits include backpressure under injected delays. The largest concurrency test permits only the existing serialized inference owner.

## Resource budget for 16 GiB installed RAM

| Consumer | Planning allowance, GiB | Basis |
|---|---:|---|
| Windows, services and graphics | 4.0 | Estimate. Hardware-reserved RAM varies by laptop. |
| Backend including Python and SQLite connection/page caches | 0.35 | Allowance above earlier 64 MB fixture and 87 MB configured working sets. |
| Desktop browser, including JavaScript and rendering | 1.0 | Earlier process-tree working set around 585 MB. Heap is a subset. Shared pages can appear in several process working sets. |
| Incremental document processing and disk cache | 0.65 | Burst estimate above the backend allowance for indexing and concurrent reads. SQLite database file size is disk usage. |
| Local model process, including the context used in the earlier measurement | 2.5 | Earlier qwen2.5:3b working-set observation of about 2.3–2.5 GiB. No model loaded for this batch. |
| Additional model context/KV growth beyond that observation | 1.0 | Scenario allowance. Depends on context length, model quantization and offload. |
| Other applications | 3.0 | Estimate for an editor and a modest interactive workload. |
| Free and reclaimable headroom | 3.5 | Planning reserve for peaks and integrated graphics. |
| **Total** | **16.0** | These allowances describe one operating scenario. |

The measured offline architecture fits a 16 GiB machine with room for the previously observed small-model process. Multiple browser sessions, a long model context, concurrent indexing or large unrelated applications can consume the reserve. A larger model needs a fresh measurement. For verification, run one local model owner and one browser workflow at a time, and schedule bulk indexing outside a memory-intensive interactive session. Larger input should encounter existing admission, file-size and page limits. Saved data and drafts remain subject to their existing retention rules.

## Design and interview notes

**Why can an async backend have slow requests?** The event loop cooperatively schedules coroutines at await points. Synchronous filesystem metadata and SQLite calls occupy the thread that executes them. FastAPI runs synchronous route handlers such as the Files listing in its thread pool. A four-reader burst measures the resulting contention and scheduler latency. Adding workers would increase concurrent filesystem and database activity. Slicing before MIME, timestamp and path formatting directly reduces CPU work per response.

**How do latency, throughput, concurrency and parallelism differ here?** Latency is elapsed time for one completed response. Throughput is responses per second. Several reads can be in flight concurrently even when only one Python thread executes a particular section at an instant. OS I/O and different processes can make progress in parallel. The production queue serializes model execution. An admission limit applies backpressure when the queue fills. A matching durable request ID returns the original run identity. Cancellation must update that identity and join or discard late work so a cancelled run cannot publish a later success.

**Where can a race occur?** Two retries could both dispatch a model turn if admission checked a request ID outside its persistence boundary. Run identity, state transitions and scoped database writes protect that boundary. A full queue can reject an admission before it acquires execution ownership. Keeping this check distinct from service time makes queue delays interpretable.

**Which queries benefit from a B-tree?** The history page constrains conversation and run sequence, then looks up messages by run and ordered ID. Composite indexes support these leading equality and range filters. A cursor continues from the last visible record. OFFSET paging is suitable for the bounded memory view with an exact total, though deep offsets require traversing skipped matches. Unicode substring matching and ordering a union of owned and linked memories may require filtering rows and sorting in a temporary B-tree. A new index consumes space and must be maintained by every relevant writer. FTS5 indexes document terms separately and has different matching semantics.

**How do you recognize an N+1 query?** Count database statements while increasing returned rows. A receipt query per message would grow with the page length. History uses a bounded batch of run IDs for source visibility. The 10,000-message fixture records the SELECT count and query plan. A scan over a small conversation list can be cheaper than maintaining another index.

**What does ACID protect in this change?** Atomic writes publish related rows together. Constraints and application invariants preserve consistency. A read transaction gives the page and count a consistent snapshot while other connections write according to SQLite locking rules. The existing commit and recovery strategy provides durability. A short last page mathematically determines the total inside that snapshot. An empty page at offset 100 can represent any total up to 100 and still needs the count.

**When does memory growth indicate a leak?** Stack frames hold call state and references, while heap allocations may outlive the call through closures, tasks, listeners or caches. Garbage collection reclaims unreachable objects. A live subscription can keep a detached DOM subtree reachable indefinitely. Compare the same warmed screen, attached DOM, post-GC heap, listener census and owner count. A bounded 64-entry notification list, a retained draft and a larger saved history each have a legitimate owner. Working set can also include resident allocator pages after objects have been released.

**Who closes a database connection or provider?** Every store transaction opens and closes its own connection, including exceptional exits. The workspace lease spans the lifespan. Shutdown waits for admitted transactions to drain, cancels or joins workers, and closes the provider and MCP resources through the owned exit stacks. Browser close disposes its execution contexts and timers. Explicit close matters on Windows even after commit, as the disposable backup experiment showed.

## Reproduction on Windows

Run from the repository root with the existing project virtual environment, installed Chrome, local dependencies and Node 24 selected on PATH. Start each benchmark as its own process. The phase runners use disposable profiles. The original and candidate functions are selected locally from the pinned Git revision and the current checkout. The Files UI recheck reads the existing accepted and baseline bundles in `.dist/phase-8.03`.

```powershell
$py = ".\llm-os\.venv\Scripts\python.exe"
$p4 = "docs/performance/phase-8.04"
$p5 = "docs/performance/phase-8.05"
$p6 = "docs/performance/phase-8.06"
foreach ($arm in 'baseline','final','pairs') { & $py -I -X utf8 "$p4/api_study.py" $arm }
foreach ($arm in 'baseline','final') {
  foreach ($group in 'ai','execution','capacity','transport') { & $py -I -X utf8 "$p4/fixture.py" 8.04 $group $arm }
  & $py -I -X utf8 "$p4/fixture.py" 8.05 storage $arm
}
& $py -I -X utf8 "$p4/equivalence.py"
foreach ($arm in 'baseline','pairs') { & $py -I -X utf8 "$p5/database.py" $arm }
& $py -I -X utf8 "$p5/contention.py"
& $py -I -X utf8 "$p5/query_checks.py"
& $py -I -X utf8 "$p4/checks.py" 8.04 backend
& $py -I -X utf8 "$p4/checks.py" 8.05 database
foreach ($arm in 'natural','profiled','control') { & $py -I -X utf8 "$p6/lifecycle.py" $arm }
& $py -I -X utf8 "$p6/processes.py"
& $py -I -X utf8 "$p6/processes.py" mixed
& $py -I -X utf8 "$p4/fixture.py" 8.06 ai final
foreach ($group in 'resource','final','eval') { & $py -I -X utf8 "$p4/checks.py" 8.06 $group }
& $py -I -X utf8 "$p6/static_checks.py"
```

## Scope and next batch

The 8.02 SDK candidate remains rejected with its original evidence. The 8.03 frontend optimization remains in the accepted desktop bundle. Manual accessibility verification and the original Phase 10 P04.03 live-model qualification remain open. The next independently scoped batch is 8.07, notifications and idle activity. Its first useful measurement is the request and wakeup rate of visible, hidden, disconnected and expired sessions at comparable idle checkpoints.

## Comparable measurements

Times below are milliseconds. An API measurement includes ASGI request handling. A store measurement includes opening and closing the production transaction. The 30-sample API matrix has raw observations for all 14 routes at all three sizes. The capacity fixture provides larger samples and tail percentiles. Differences on untargeted controls describe run-to-run variation.

| Workload and statistic | Before | After |
|---|---:|---:|
| Files API, 1,000 members, median / p95 | 117.105 / 145.770 | 57.815 / 78.967 |
| Files serial throughput, requests/s | 8.31 | 17.40 |
| Files process CPU, ms per 30 reads | 3,562.5 | 1,671.9 |
| Process working set after 1,000-record API matrix, bytes | 71,524,352 | 71,323,648 |
| Four concurrent reads, 5 ms scheduling probe, p95 lateness | 26.381 | 13.200 |
| Health median / p95 | 0.522 / 0.833 | 0.656 / 0.916 |
| Messages API median / p95 | 3.085 / 4.422 | 4.509 / 6.230 |
| Two-call read, original 30-sample p95 gate | 65.121 | 86.733 |
| Cancellation ACK p95, 40 cancellations | 18.654 | 17.346 |
| Owned jobs after each execution batch / new tasks after shutdown | 0 / 0 | 0 / 0 |
| Warm TCP connections after shutdown | 0 | 0 |
| Latest 50 messages from 10,000, store p95 | 2.537 | 2.647 |
| Latest 50 messages from 50,000, store p95 | 1.872 | 1.865 |
| Memory search, 10,000 records, zero-hit API p95, paired | 42.112 | 24.026 |
| Full-page memory store p95, 100 hits, historical workload | 23.240 | 23.868 |
| Task history ASGI p95, 5,000 tasks | 4.651 | 4.366 |
| Mixed writer transaction p95, first same-database control | 42.075 | 42.115 |
| Durable two-commit insert at 10,000 messages, p95 | 16.890 | 13.289 |
| Message API example, single instrumented SQL transaction scope | 2.155 | 2.973 |

The ASGI matrix includes creation, preview, indexed document search, Memory, approvals, task events, settings and notification updates. Zero errors were observed in the measured sequential and four-reader requests. The JSON timing field includes decoding an existing response before encoding it again. TCP residual includes client decoding and scheduling. The queue, provider, SQLite and dispatch timers have separate measurement boundaries. [API baseline](docs/performance/phase-8.04/baseline-api.json) · [API final](docs/performance/phase-8.04/final-api.json) · [Store baseline](docs/performance/phase-8.05/baseline-storage.json) · [Store final](docs/performance/phase-8.05/final-storage.json)

## Resource outcome and combined acceptance

The natural browser working set was 524,627,968 → 631,787,520 bytes from warm-up to cycle 1,000. Post-GC heap in a separate run was 5,456,604 → 7,285,076 bytes. At cycles 250, 500 and 1,000, post-GC listeners and DOM nodes were constant at 332 and 1,341. Diagnostic console cleanup and a heap snapshot found zero detached roots in the browser-native control. The dedicated mixed backend used 84,529,152 → 85,762,048 working-set bytes and 67,162,112 → 68,194,304 private bytes. Its handles fell from 307 to 282. All 180 connections closed. Shutdown left one thread, zero asyncio tasks, jobs or transactions, and released the workspace lease. These are state comparisons over a finite workload. Exact lifetime heap convergence and live-model headroom remain unmeasured. [All seven checkpoints and ownership analysis](docs/performance/phase-8.06/README.md)

No resource code change was justified. Forced collection in the application and speculative eviction were rejected at the hypothesis stage. Two benchmark defects were corrected: the Windows backup needed explicit connection close, and the handle probe needed a pointer-width process handle. Running MCP through the core interpreter also exposed a harness configuration error; the offline optional-extra verification passed. No functional product defect required a change beyond the two measured performance improvements.

| Qualification | Result |
|---|---|
| [8.04 backend/API](docs/performance/phase-8.04/ACCEPTANCE.md) | 30/30; orchestration, cancellation, capacity and worker ownership gates passed |
| [8.05 SQLite](docs/performance/phase-8.05/ACCEPTANCE.md) | 30/30; selective p95 improved, exact ordering, visibility, restore and paired writer/task controls passed |
| [8.06 resource lifecycle](docs/performance/phase-8.06/ACCEPTANCE.md) | 30/30; shutdown, retries, approvals, cancellation and hard restart verified |
| Combined item count | 90/90 phase-specific items |

## Frozen evaluation and release gates

The original offline suite scored 60/60. Independent routing scored 38/38 on discovery and 24/24 on confirmation. Original grounding scored 57/60 (R24, R48, R60); the revised frozen regression scored 58/60 (R24, R48), its independent confirmation scored 43/44 (C34), and the final held-out set scored 27/27. Each result was compared to the historical count and exact list of missed IDs. This batch did not train or tune against those misses. [Comparison receipt](docs/performance/phase-8.06/checks-eval.json)

Phase 10 P04.03 still requires the original 6/6 pilot, at least 11/12 on each of three trials, correct missing-owner abstention, zero invented file contents or unauthorized effects, and completion within every deadline on the release candidate. Physical assistive-technology, touch, keyboard and Windows contrast checks remain pending. These offline fixtures do not qualify the release candidate for live-model use. [Original gate](PHASE8_PERFORMANCE_MASTER_PLAN.md)

The combined final checkout repeated the thirty-call execution gate after the SQLite change. Read orchestration p95 was **70.074 ms** with a 62.825 ms median. The standalone mixed backend consumed 1.313 CPU seconds between warm-up and the last checkpoint. Its active event-loop task census was six at both checkpoints. Instrumentation counted 39 opened/39 closed SQLite connections at warm-up and 180/180 by cycle 1,000. The paired memory test subsequently compared another 144 combinations of linked/owned visibility, Unicode, pagination and ordering against the checkpoint implementation. [Final execution gate](docs/performance/phase-8.06/final-ai.json) · [Connection, thread and process counters](docs/performance/phase-8.06/mixed-processes.json) · [Statement-count verification](docs/performance/phase-8.05/query-checks.json)

| Resource comparison, same workload | Warm Desktop | Cycle 1,000 |
|---|---:|---:|
| Natural JS heap, bytes | 11,191,928 | 19,587,908 |
| JS heap after diagnostic GC, separate run, bytes | 5,456,604 | 7,285,076 |
| Natural browser tree working set, bytes | 524,627,968 | 631,787,520 |
| Post-GC nodes / listeners | 1,325 / 329 | 1,341 / 332 |
| Isolated mixed backend working set / private bytes | 84,529,152 / 67,162,112 | 85,762,048 / 68,194,304 |
| Isolated backend CPU seconds since process start | 2.031 | 3.344 |
| Backend handles / driver handles | 307 / 279 | 282 / 282 |
| Live backend tasks / jobs / active transactions | 6 / 0 / 0 | 6 / 0 / 0 |
| Actual SQLite connections opened / closed cumulatively | 39 / 39 | 180 / 180 |

## Combined verification

| Check | Final result |
|---|---|
| Complete backend | 513 passed, one existing optional Matrix skip |
| Explicit backend groups | Permissions 54, contracts 100, reliability 55, persistence 36, execution 21, independent review 12, grounding 45, hard crashes 5 passed. These overlap the full suite. |
| Frontend | Commands 3/3 and windows 7/7; production frontend and bridge builds each ran TypeScript successfully. |
| Browser groups | Assistant 6, Files 4, Memory 4, Tasks 6, task checklist 6, Approvals 4, Settings 4, Palette 5, onboarding 10, browser/protocol 13, accessibility 6 passed. |
| Shell, desktop and layout | Both desktop workflow groups passed. Seven applications × 14 viewports = 98 layout checks. Twenty automated accessibility states had zero violations. |
| Journeys | A–G passed in both builds. All 25 revised handover assertions passed in each build. |
| Packaging | The offline installed-wheel startup/reload/close smoke passed. Local optional MCP process startup, failure, re-enable and teardown passed in its disposable environment. |
| Static | Python compilation and Git whitespace checks passed. Ruff matched 27 inherited findings by filename, rule and line; zero new findings. Frozen scorer and corpus checks passed. |
| New performance regressions | 192 full directory responses, 144 linked/owned memory projections, two independent writer/task controls and matched-view resource checkpoints passed. |

[Final group exits and counts](docs/performance/phase-8.06/checks-final.json) · [Static and frozen-source verification](docs/performance/phase-8.06/checks-static.json) · [Responsive layout](docs/performance/phase-8.06/layout.json) · [Development handover](docs/performance/phase-8.06/handover-development.json) · [Production handover](docs/performance/phase-8.06/handover-production.json)

**Retained Phase 8.03 Files improvement on the final backend.** Two independent 20-pair browser series measured first usable row latency. Series 1 median was 366.75 → 69.60 ms (297.15 ms saved, 81.0%) and p95 was 372.2 → 70.9 ms. Series 2 median was 366.80 → 68.10 ms (298.70 ms saved, 81.4%) and p95 was 371.6 → 74.3 ms. Both snapshots used the same final backend and disposable 50-file fixtures. The matrix includes repeat-open behavior and request counts. All 35 combined regression commands completed successfully. [First comparison](docs/performance/phase-8.06/files-compare-1.json) · [Second comparison](docs/performance/phase-8.06/files-compare-2.json)

## Changed-file inventory

The runtime edits are [api/workspace.py](llm-os/nanobot/api/workspace.py) and [session/memory_manager.py](llm-os/nanobot/session/memory_manager.py). The batch updated PROJECT_MASTER_PLAN.md, PHASE8_PERFORMANCE_MASTER_PLAN.md, PERFORMANCE_BASELINE.md, SYSTEM_ARCHITECTURE.md, DATABASE_DESIGN.md and EXECUTION_ARCHITECTURE.md, and added this report. The accepted frontend source and earlier phase evidence are pre-existing workspace changes. This batch added the following files under docs/performance.
- **phase-8.04** — ACCEPTANCE.md, api_study.py, baseline-ai.json, baseline-api.json, baseline-capacity.json, baseline-execution.json, baseline-transport.json, checks.py, checks-backend.json, directory-equivalence.json, equivalence.py, final-ai.json, final-api.json, final-capacity.json, final-execution.json, final-transport.json, fixture.py, pairs-api.json, README.md.
- **phase-8.05** — ACCEPTANCE.md, baseline-storage.json, baseline-study.json, checks-database.json, contention.py, database.py, final-storage.json, paired-contention.json, pairs-study.json, query_checks.py, query-checks.json, README.md.
- **phase-8.06** — ACCEPTANCE.md, checks-eval.json, checks-final.json, checks-mcp.json, checks-resource.json, checks-static.json, control-lifecycle.json, control-progress.json, files-compare-1.json, files-compare-2.json, final-ai.json, handover-development.json, handover-production.json, journeys-development.json, journeys-production.json, layout.json, lifecycle.py, mixed-processes.json, natural-lifecycle.json, natural-progress.json, processes.py, profiled-lifecycle.json, profiled-progress.json, README.md, score-final_ground.json, score-ground_confirmation.json, score-ground_regression.json, score-original_ground.json, score-routing.json, score-routing_confirmation.json, score-routing_discovery.json, score-workload.json, separate-processes.json, static_checks.py.
