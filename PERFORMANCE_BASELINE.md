# Phase 8.01 performance baseline

**Decision, 28 December 2026.** On the Phase 7 implementation, starting the Python backend costs roughly one second before a paired health read. Importing the server accounts for 784 ms median. Once running, a real authorized local file read with a deterministic two-call provider completed in 58 ms at p95. An unattended completion notice could take 15 seconds to reach the desktop. These are different user waits with different remedies. The first proposed change is a measured startup experiment. [Plan](PHASE8_PERFORMANCE_MASTER_PLAN.md) · [Evidence ledger](docs/performance/phase-8.01/ACCEPTANCE.md) · [Reproduction and raw measurements](docs/performance/phase-8.01/README.md)

## Reference conditions

Local branch `main`, Phase 7 HEAD `352747780fe7b05505c665f729536e5b795ddc22`, clean at intake. All workloads use temporary synthetic histories, paired loopback or in-process clients and the installed production code. Receipts use UTC. Times below are wall-clock milliseconds unless otherwise labeled. Slash-separated pairs are median / nearest-rank p95. Measures with six observations have their maximum as p95. CPU seconds, working-set bytes and JavaScript heap describe different resources.

| System | Measured environment |
|---|---|
| Host | Windows 11 Home Single Language x64 build 26300, Ryzen 7 5800HS, 8 cores / 16 logical processors, integrated AMD Radeon |
| Memory and disk at preflight | 16 GiB installed, 15.41 GiB visible to Windows, 2.51 GiB available, 147.85 GiB free on the project volume |
| Backend | Python 3.12.16, SQLite 3.54.1, FastAPI 0.168.5, Uvicorn 0.58.0, Pydantic 2.14.4 |
| Desktop and verification | Chrome 159.0.8154.112, Node 24.24.0, React 19.2.4, Zustand 5.0.12, Vite 6.4.6, Playwright 1.57.0, pytest 9.2.0, Ruff 0.17.8 |
| Providers | Ollama executable available. Current measurements use deterministic adapters. Historical model qualification uses separate evidence. |

Available RAM changes as Windows reclaims caches and other applications work. Browser workloads ran at bounded scale. OS file caches, power management, compositor scheduling and other applications were uncontrolled. The dataset, transport, endpoints and warm-up matter as much as the machine model. [Environment receipt](docs/performance/phase-8.01/environment.json)

## Startup

```mermaid
sequenceDiagram
    participant P as Python process
    participant A as API and runtime
    participant D as SQLite
    participant C as Chrome
    participant R as React desktop
    P->>A: Import server and construct app
    A->>D: Initialize isolated history and lease
    A->>A: Validate configuration and activate runtime
    C->>A: Request pairing page and assets
    C->>R: Evaluate modules, attach DOM and present a frame
    R->>A: Submit pairing code and check readiness
    R->>A: First Files interaction
    A-->>R: Workspace listing
```

The startup comparison interleaved page order and launched 20 fresh Chrome processes per page type. Each cold navigation was followed by one same-context revisit. Cold here means fresh browser process and profile, with normal OS caching. Each page was brought to the front. Focus and visibility were recorded. Chrome launch precedes the navigation time origin. React mount is observed via the first main/form DOM attachment. It includes dependency and DOM work. An observer locating a control can report visibility before Chrome records its first presented frame.

| Page and browser state (20 each) | HTML end | DOM attachment | First contentful paint | Control or pairing field visible | Pair submit to Connected | First Files action to search controls |
|---|---:|---:|---:|---:|---:|---:|
| Production, fresh | 7 / 10 | 64 / 85 | 416 / 440 | 106 / 144 | 143 / 155 | 430 / 454 |
| Production, revisit | 4 / 6 | 22 / 31 | 68 / 72 | 38 / 55 | 123 / 130 | 343 / 359 |
| Development, fresh | 6 / 41 | 148 / 179 | 438 / 524 | 190 / 227 | 154 / 171 | 230 / 273 |
| Development, revisit | 4 / 7 | 48 / 74 | 68 / 92 | 63 / 91 | 125 / 137 | 342 / 356 |
| Plain HTML, fresh | 5 / 7 | 15 / 21 | 524 / 560 | 63 / 87 | — | — |
| Plain HTML, revisit | 2 / 3 | 7 / 10 | 28 / 44 | 26 / 39 | — | — |

Fresh Chrome launch for production was 177 / 208 ms. Production JS and CSS resource durations summed within type were 16.85 and 14.45 ms median. Fetches overlap. Production transferred 277,788 bytes on both fresh navigation and revisit in this host. The revisit benefits from a running process even when assets transfer again. Development transferred about 3.92 MB cold and 5.7 kB warm. The development JS measure counts URLs ending in `.js` and omits transformed TypeScript URLs.

The 250 ms investigation trigger was exceeded again. The minimal control reached its DOM sooner yet painted later than the application in fresh Chrome. That directly rules out attributing the whole threshold excess to application code. In a separate production trace, accumulated Layout was approximately 11.4 ms, FunctionCall 6.9 ms, UpdateLayoutTree 5.5 ms, ParseHTML 1.5 ms and EvaluateScript 0.9 ms. CSS parsing accounted for 0.5 ms and paint events for 0.34 ms in that production trace. The plain control spent 4.71 ms in Layout and 0.10 ms in Paint. Trace spans can nest, and one navigation cannot characterize a tail. Chrome scheduling, delayed presentation and Windows/GPU contributions remain unresolved. A physical compositor timestamp and an exclusive React initialization interval are unavailable. The first Files clock ends when the search control is attached and visible. It includes automation actionability and selector observation. The separate warm sampler checks that the expected filename is actually visible. [Interleaved samples](docs/performance/phase-8.01/startup.json) · [Filtered Chrome timeline](docs/performance/phase-8.01/startup-trace.json)

| Fresh backend process, 20 samples | Median / p95 ms |
|---|---:|
| Process creation to first Python marker | 37.3 / 40.7 |
| Server import including module-level app creation | 783.8 / 864.8 |
| Additional configured app construction | 0.35 / 0.41 |
| Configuration read and validation | 12.25 / 14.47 |
| First SQLite initialization | 25.29 / 26.58 |
| Synthetic runtime activation | 2.43 / 2.74 |
| Lifespan entry including initialization | 43.98 / 46.88 |
| Paired in-process health request | 2.10 / 2.54 |
| Process launch to first paired health | 997.5 / 1093.5 |
| Lifespan shutdown | 1.74 / 1.95 |

The end-to-end process clock also includes the private fixture setup and client pairing. Nested stages do not add to a critical path. In three separate import profiles, the application module was approximately 701 ms inclusive, FastAPI 330 ms, httpx 132 ms and the MCP tool module 121 ms. Exclusive costs included about 48 ms in FastAPI OpenAPI models. Shared dependencies make the inclusive numbers overlap. Which dependencies can safely move off the startup path is still open. [Fresh processes](docs/performance/phase-8.01/backend.json) · [Import timings](docs/performance/phase-8.01/imports.json)

## Comparable Phase 7 replay

| Same or related observation | Previous independent | Current first replay | Interpretation |
|---|---:|---:|---|
| Cold production FCP | 438 and 458 ms median | 410 / 536 ms, max 668, n=20 | Interleaved production median 416 ms. Both runs exceed investigation threshold. |
| Warm Files ready | About 25 ms | 26.81 / 28.05 ms, n=100 | Warm panel, actual fixture filename visible, same selection endpoint. |
| Entry JS / CSS gzip | 76,756 / 8,439 bytes | 76,756 / 8,439 bytes | Identical with the same compressor settings. |
| JS heap after 50 cycles | 4.95 MB | 4.946 MB | Same workload and forced-GC checkpoint. |
| File list, 80 files | 18.96 ms median | 11.34 / 11.88 ms | Previous quiet repeat was 12.89 ms. Workspace and OS cache conditions matter. |
| Memory search, 80 records | 6.11 ms median | 3.64 / 3.93 ms | Previous quiet repeat 3.97 ms. |
| Task page, 80 runs | 6.05 ms median | 3.36 / 3.66 ms | Previous quiet repeat 3.53 ms. |
| Unattended badge delivery | 14.02 s, one observation | 4.91–15.02 s, n=6 | Deliberate placement in the 15 s heartbeat explains most of the range. |

The repeat cold FCP median was **474 ms** (p95 520, range 452–544), compared with 410 ms on the first replay and 416 ms in the interleaved production arm. Repeated warm Files readiness was 25.27 / 30.62 ms. At cycle 100 the repeat again had 532 nodes, 248 listeners and 5.18 MB post-GC heap. Idle renderer task time was 0.030 s and host CPU was 0.109 s for the second minute. [Stability replay with ranges](docs/performance/phase-8.01/repeat/stability.json)

In the second series, median Files/Memory/Tasks reads were 14.48/4.55/4.42 ms. This within-session variation is another reason to use paired comparisons. [Page replay with ranges](docs/performance/phase-8.01/repeat/pages.json)

The current API page comparison used 20 rounds with 20 items requested per page. First message page was 2.95 / 3.55 ms. The same product revision produced all current observations. Browser scheduling and host pressure are plausible contributors to variation. These runs establish a baseline and cannot demonstrate a product improvement. [Phase 7 comparison](PHASE7_INDEPENDENT_REVIEW.md) · [Page timings](docs/performance/phase-8.01/pages.json) · [Stability replay](docs/performance/phase-8.01/stability.json)

## Frontend workflow and rendering costs

The production browser sampler used six passes through the paired desktop. A pass includes Playwright actionability, real UI navigation and two animation frames. The long conversation has 500 messages across 250 completed turns. Loading its latest page and requesting an older page exercise bounded rendering. The repeated, warmed Files sampler above uses a DOM click with a different clock. They answer different questions.

| Production interaction, n=6 each | Median ms | p95 ms | Min–max ms |
|---|---:|---:|---:|
| Open Assistant | 76.1 | 117.6 | 74.9–117.6 |
| Switch to short conversation | 145.3 | 161.9 | 144.2–161.9 |
| Switch to latest page of 500-message conversation | 130.1 | 147.2 | 129.2–147.2 |
| Load an older page | 162.9 | 179.3 | 161.0–179.3 |
| Open Files | 79.8 | 80.3 | 79.2–80.3 |
| Open and verify file preview | 450.3 | 460.9 | 140.4–460.9 |
| Search indexed text and verify returned excerpt | 424.4 | 456.5 | 408.1–456.5 |
| Open Memory | 79.4 | 80.3 | 78.4–80.3 |
| Search memories and verify matching row | 396.8 | 729.9 | 395.3–729.9 |
| Open Tasks | 80.5 | 96.4 | 77.3–96.4 |
| Open Approvals | 94.7 | 129.0 | 78.9–129.0 |
| Open Settings | 79.6 | 95.8 | 62.8–95.8 |
| Switch theme | 41.4 | 42.2 | 26.3–42.2 |
| Open Command Palette | 77.9 | 441.8 | 62.1–441.8 |
| Open Notification Center | 57.3 | 436.9 | 55.3–436.9 |
| Drag window | 189.6 | 273.1 | 188.1–273.1 |
| Resize window | 179.5 | 180.2 | 178.8–180.2 |

The built entry is 242,398 bytes JS and 34,790 bytes CSS uncompressed. All emitted JS totals 375,731 bytes. The entry has ten dynamic import edges. React DOM dominates the Rollup pre-minification attribution at 561,283 rendered characters, followed by application/Vite at 76,078, React at 20,311, scheduler at 11,468 and Zustand at 1,608. These are source contributions, so they cannot be summed as compressed network payloads. Entry gzip from Node's default compression can differ from the Phase 7 Python comparison. Shell CSS is the largest tracked stylesheet at 21,958 source bytes, followed by styles/index.css at 7,923. The inventory includes a development showcase stylesheet. Production entry sizes come from the built bundle. [Bundle and stylesheet inventory](docs/performance/phase-8.01/bundle.json)

Across 20 development switches, AppShell rendered 20 times at 9.8 / 11.5 ms inclusive, FileViewer 21 times at 1.5 / 1.8 ms, Settings six times at 1.0 / 1.7 ms and Icon 710 times at 0.0 / 0.1 ms. On production, repeated long-page views produced four root commits per pass. Theme changes produced one. Root commits can include asynchronous updates. App imports the pairing form and shell eagerly. The shell uses lazy boundaries for Assistant, Files, Settings, Memory, the launcher and Notification Center. WindowManager subscribes separately to stack, active window and shallow-compared window IDs. The shell reads the window store imperatively for an action. Navigation legitimately updates shell children. These details matter when interpreting render counts. A broad memoization or store-subscription rewrite has no demonstrated payoff. Profile a single high-cost first-use action before changing selectors, splitting more modules or virtualizing already paginated history. [Component profile](docs/performance/phase-8.01/render.json) · [Production workflows](docs/performance/phase-8.01/browser.json)

## Backend, execution and provider boundaries

```mermaid
sequenceDiagram
    participant UI as Paired browser
    participant API as API
    participant DB as SQLite
    participant Q as Serial worker
    participant P as Fixture provider
    UI->>API: Submit with request ID
    API->>DB: Authorize and admit, or return existing receipt
    API->>Q: Queue admitted work
    Q->>P: Send bounded context and selected tools
    P-->>Q: Request authorized file read
    Q->>Q: Check workspace and read bounded file
    Q->>P: Return observed content
    P-->>Q: Answer
    Q->>DB: Persist terminal state, source receipts and events
    UI->>API: Read progress or refresh notice cursor
```

| Boundary and dataset | Median / p95 ms | What the clock includes |
|---|---:|---|
| Health, loopback TCP, 30 after warm-up | 1.51 / 1.74 | Client call through JSON parse, one reused connection |
| Same request inside server, through headers | 0.32 / 0.50 | Middleware through response headers |
| Matched residual | 1.16 / 1.36 | Transfer, middleware tail, scheduling and client work |
| Request model validation / serialization, n=100 each | 0.002 / 0.002 and 0.001 / 0.002 | Small synthetic request, in process |
| Authorized bounded file read, n=100 | 0.64 / 0.71 | Local workspace operations with OS cache |
| End-to-end two-call read, 30 after warm-up | 49.14 / 58.06 | Authenticated ASGI endpoint through verified returned content |
| Deterministic provider call in that read | 0.11 / 0.23 | Fixture checks and response construction |
| Admission / duplicate receipt, 120 each | 8.18 / 10.07 and 3.58 / 4.34 | Durable submit and replay |
| Queue wait / execution, 100 started runs | 70.40 / 142.15 and 22.97 / 49.97 | Concurrent fixture batches, 15 ms programmed provider wait |
| Cancel ACK / cleanup, 40 | 11.19 / 12.30 and 17.01 / 22.89 | Separate acknowledgement and underlying completion |
| SQLite write, 40 | 3.87 / 4.30 | Individual production transaction |

In an instrumented replay of the same two-call read, p95 end-to-end was 98.90 ms. The registry dispatch took 1.16 / 1.55 ms, including 1.06 / 1.44 ms in the read implementation. Matched per-call time outside the read body was 0.079 / 0.120 ms. Both end-to-end samples meet the original 150 ms gate. Differences between runs include host conditions and the extra timing wrappers. [Instrumented read replay](docs/performance/phase-8.01/repeat/ai.json)

On repeat, fixture cancellation ACK p95 was 16.73 ms for the ordinary workload and 14.07 ms under capacity. [Ordinary replay](docs/performance/phase-8.01/repeat/execution.json) · [Capacity replay](docs/performance/phase-8.01/repeat/capacity.json)

Under a deliberate admission burst, 384 runs were accepted and 24 further submissions received the expected overload response. Outcomes were 300 completed, 72 cancelled and 12 expected failures. The queue reached 364 / 568 ms while execution was 25 / 43 ms. The capacity sampler holds the processing lock while admitting each batch. It measures contention under that schedule and does not identify a fair-policy defect. The workload checked duplicate IDs, terminal events, closure of transactions and zero new async tasks after shutdown. The smaller workload used 4.70 CPU seconds in 5.53 seconds (85% of one core). The capacity run used 12.38 CPU seconds in 18.89 seconds. These are whole harness CPU measurements. [Execution](docs/performance/phase-8.01/execution.json) · [Capacity](docs/performance/phase-8.01/capacity.json) · [Transport](docs/performance/phase-8.01/transport.json)

A 5 ms scheduling probe observed idle wake lateness 10.93 / 11.36 ms and indexing lateness 3.57 / 15.16 ms. A separate health-plus-sleep probe during indexing returned 14.34 / 17.25 ms. Windows timer resolution, sleep scheduling and work overlap affect these measures. The tails justify retaining a regression probe. They do not isolate a synchronous call to offload. One live TCP connection during the sampled request and zero after shutdown support the current connection lifecycle.

## SQLite, memory and retrieval

| Initial messages | Latest 50 median / p95 ms | Bounded context median / p95 ms | Database bytes after workload |
|---:|---:|---:|---:|
| 100 | 1.340 / 2.666 | 1.393 / 1.564 | 208,896 |
| 1,000 | 1.342 / 2.271 | 1.400 / 1.503 | 520,192 |
| 10,000 | 1.331 / 2.26 | 1.409 / 1.576 | 3,477,504 |

The transcript plan uses the ordered runs and messages indexes, with four SELECTs for the latest page and seven for bounded context. The list-conversations example scans and sorts conversation rows. The tested history sizes scale messages within a conversation. This does not establish a many-conversation bottleneck. The schema is version 7. History initialization reads the schema version, rejects unknown versions and unversioned nonempty stores, and applies missing scoped upgrades for runs, passage receipts, memories and approvals. Existing migration and idempotent initialization paths retain transactions, ownership, foreign keys and validation. Fresh initialization and reopen behavior are covered. Production-size migration wall time remains unmeasured.

At 10,000 explicit memories, scoped and linked candidates use indexed branches. Exact count takes 3.67 / 3.85 ms and the sorted page 3.72 / 3.77 ms on a warm connection. The page plan also uses a temporary ordering B-tree. Unicode substring matching applies a fold to candidate text in both passes. The complete production store call took 11.62 / 11.88 ms. At 5,000 runs the task query seeks by integer key, then joins via existing indexes, at 0.041 / 0.046 ms SQL or 2.69 / 3.15 ms through ASGI. Serializing a sample memory page took 0.034 / 0.048 ms. No general missing index was established.

Production transactions open scoped connections and select `BEGIN IMMEDIATE` for writes. In 20 two-thread read/write pairs, memory reads took 13.08 / 13.42 ms and revision writes took 30.82 / 31.65 ms. This includes connection, locks, SQL and commit. Exclusive lock wait was not instrumented. Deleting the synthetic conversation cascaded in 66.09 ms, freed 679 pages for reuse, and passed the integrity check. A freelist explains why logical deletion need not immediately shrink the file. Schema or connection-pool changes would need privacy, locking and crash tests.

| Documents | Scopes | Total full build (ms) | One changed, median / p95 ms | Warm top-three retrieval, median / p95 ms |
|---:|---:|---:|---:|---:|
| 10 | 1 | 69.85 | 11.61 / 12.31 | 2.00 / 2.13 |
| 100 | 1 | 780.99 | 7.77 / 8.18 | 2.26 / 2.59 |
| 500 | 4 | 3,308.55 | 11.94 / 12.67 | 1.96 / 2.28 |

A separate rebuild on fresh synthetic data took 311 ms for 100 documents and 1,666 ms for 500. This large between-run difference was not caused by a production code change. No exclusive disk or cache counter attributes it. At 10k memories the repeat store call reached 14.23 / 22.35 ms. [Storage replay with ranges](docs/performance/phase-8.01/repeat/storage.json)

The 500-document total combines four separately authorized 125-document workspaces. The 100-document build was one full build in four batches (199 ms median). Warm lexical FTS5 ranking and version-checked excerpts are inexpensive at this scale. Full indexing performs bounded reads, chunking, validation and writes. Their individual shares still need profiling. An incremental update already exists. A future change would target redundant rebuild work **if observed**. [Plans, dataset details and integrity checks](docs/performance/phase-8.01/storage.json) · [Schema and migration design](DATABASE_DESIGN.md)

## Resource lifecycle and notifications

The fresh configured backend used 64.08 MB working set and 50.39 MB private memory at the median. A separate seven-process Chrome census went from 459 to 552 to 585 MB summed working sets and from 258 to 365 to 378 MB private usage across increasingly varied workflows. Shared pages can be counted in more than one working set. Browser-wide process memory and renderer heap are different measurements. The initial mixed UI census was taken without forced GC and varied in DOM/listener counts as views and pending garbage changed. It does not support a leak diagnosis.

In a comparable same-view census after forced GC at 1, 10, 25, 50 and 100 navigation **and** window cycles, all five checkpoints had one document, 532 nodes, 248 listeners, zero jobs and zero open transactions. Heap was 4.34, 4.73, 4.86, 4.95 and 5.18 MB. Harness working set went from 84.74 to 86.59 MB. Heap increased 0.24 MB from cycle 50 to 100. Stable structural counts demonstrate cleanup for this workload. A long-session heap plateau remains unconfirmed. Resource release after shutdown included the history lease, jobs and pending work. TCP showed six async tasks during a request and zero surviving connections after server shutdown.

Over 60 visible idle seconds the renderer accumulated 0.022 s of task duration and the Python host 0.141 CPU seconds. The client sent four readiness reads and one conversation refresh. The mixed browser workload observed one active interval at all three census points. Controlled hidden input generated zero health reads over 16.5 s. Restoring visibility triggered a read. This exercises the visibility handler directly. Native Windows occlusion, energy use in joules, laptop battery discharge, per-core hardware counters and GPU utilization are unavailable in this audit. Energy implications below follow wakeup counts only.

| Insertion after automatic readiness response | Unattended notice delay, two observations |
|---|---:|
| Immediately | 15.02 s, 15.00 s |
| 5 seconds | 10.98 s, 10.98 s |
| 11 seconds | 4.91 s, 4.92 s |

These are end-user observation times. The assertion polls a rendered badge and can add detection delay. The final replay returned 10.48 s median and 15.03 s p95 across the same six phase offsets. The feed shares a 15 s readiness interval, an in-flight guard and a cursor. Visibility and network events trigger refresh, the request has a timeout, and cleanup aborts the read and removes listeners. Active run observation and unattended workspace-wide notices have different delivery paths. [Polling implementation](os_frontend/src/components/AppShell.tsx) · [Initial notice and resource measurements](docs/performance/phase-8.01/browser-initial.json)

| Design choice | Delivery and resource implications | Engineering and authorization cost |
|---|---|---|
| Existing shared polling | One periodic opportunity per 15 s while visible, low measured idle work | Keep paired cursor reads, deduplication and reconnect catch-up |
| Reuse active execution events | Already observed terminal outcomes can become visible immediately in the active view | Requires common event identity, owner rotation, deletion and duplicate tests. Other conversations still need catch-up. |
| Adaptive polling | Shorter foreground interval while work is known to be live | More wakeups and peak reads. Bound rate, use jitter/backoff and restore idle interval. |
| Long polling | A held request can complete on an event | Timeout, reconnect, cancellation and idle connection per waiting client |
| Server-Sent Events | One-way ordered feed suits notices | Authenticated streaming, bounded replay, slow-client backpressure and session revocation. Native EventSource lacks an arbitrary bearer-header option. |
| WebSockets | Bidirectional low-latency updates | New authenticated session lifecycle, origin checks, replay and backpressure for a one-way need |

Keep the shared heartbeat. If quicker feedback for the current run is a product priority, test reuse of a terminal event already received, with cursor reconciliation. A workspace-wide immediate delivery requirement would need a separate product decision and load profile.

## Agent and token costs

Two measured passes through 60 frozen offline cases achieved 120/120 expected outcomes, including expected faults. Their HTTP median / p95 was 34.18 / 118.23 ms. Routing was 0.079 ms median, context fit 0.030 ms, schema validation 0.010 ms, batch preflight 0.031 ms and fixture provider 0.010 ms. Twelve measured retry waits had a 76.18 ms median. Tool selection, permissions and read evidence remain part of the measured path. Retry budgets bound how long a transient failure can delay the answer.

A separate store comparison selected 18 messages with an estimated input of 1,695 units using legacy fit and 1,702 using selected memory and fit. Median construction grew from 0.65 to 1.71 ms, with one memory selected and one omitted. The frozen profiler counted an offline surrogate vocabulary over 91 warm-up envelopes, median 114, p95 303 and maximum 1,022 pieces. These cannot be interpreted as actual Qwen tokens. Actual provider usage, inference-time KV cache and model working set were unavailable. Candidate sources of extra cost include resending schemas after tool calls, retry prefill and selecting stale context. No live saving has been demonstrated. Preserve evidence-backed citations, permissions, budgets and deadline behavior. [Offline measurements](docs/performance/phase-8.01/ai.json) · [Evaluation contracts](AI_EVALUATION.md)

Historically, the installed quantized 3B model at 2,048 context reported 4.081 s load, 0.485 s prompt evaluation, 4.591 s to first nonempty token and 4.654 s wall time on a tiny smoke prompt. The reported 30.3 generated tokens/s came from two tokens. It is insufficient to predict real task throughput. Weights and KV cache share the laptop's memory budget with Windows, the backend and the browser. Today's 2.51 GiB available is a point-in-time observation. Live performance and P04.03 still require a separately authorized release-candidate run under the original thresholds. [Historical live report](LIVE_MODEL_EVALUATION.md)

## Optimization priorities and budgets

No P0 stability or resource defect was demonstrated. Benefit estimates below name the span that could improve. No production speedup was measured.

| Rank / ID | Component, cost and user impact | Evidence and mechanism | Proposed experiment and expected benefit | Effort / regression risk | Dependency / phase |
|---|---|---|---|---|---|
| 1 · P1 F01 | Cold backend import 784 ms of ~997 ms to paired health | Fresh processes and import stacks show framework and optional integration fan-out. Deferrable fraction unknown. | Trace actual CLI and trial one verified optional dependency. Reduce startup by its exclusive avoidable share. Check first use. | Small–medium / delayed failure or import cycles | Cold/first-use matrix, 8.02 |
| 2 · P1 F02 | Unattended completion can wait 15 s | Six phase-offset observations follow heartbeat cadence | Reuse authenticated active-run terminal events and keep catch-up. Could remove most remaining interval for a watched run only. | Medium / duplicate or cross-session notices | Stable event IDs, 8.07 |
| 3 · P2 F03 | Cold DOM 64 ms, first production Files action 430 ms | Chrome control also paints late. First action includes UI, request and automation. | Split click dispatch, request, result commit and presentation. Defer only measured first-use work. Potential saving bounded by attributed app portion. | Small probe, medium change / focus and loading regressions | Phase 7 desktop harness, 8.02–8.03 |
| 4 · P2 F04 | 100-document full build 781 ms, one changed 7.8 ms | Writes and reads during explicit index build dominate lookup, warm retrieval 2.26 ms | Profile parsing vs version validation vs commit. Reuse existing incremental path wherever redundant full work is proven. | Medium / missed invalidation or stale citation | Synthetic scopes and frozen grounding, 8.08 |
| 5 · P2 F05 | At 10k memories exact count and page consume ~7.4 ms combined, full call 11.6 ms | Two scoped Unicode filters and sorted page. Browser search also waits for debounce. | Compare a compatible bounded one-pass strategy or cursor design under realistic term selectivity. Save repeated scans only if UI benefits. | Medium / wrong total, Unicode matching or owner scoping | Corpus and UI contract, 8.05 |
| P3 F06 | Post-GC +0.24 MB from 50 to 100 cycles | Stable DOM and listeners, incomplete evidence of long-session growth | Extend matched-view samples before considering eviction. Benefit is confidence or an identified retained object. | Small / low for profiling | Same browser/GC protocol, 8.06 |
| P3 F07 | Serial worker queue p95 568 ms in saturated fixture | Deliberate backlog, bounded overload and correct cleanup | Preserve concurrency guarantee. Revisit priority only if ordinary interactive queues show a problem. | Medium / fairness, duplicates | Durable state and model resource budget, 8.04 |

**Budgets for candidate review.** Retain section 27 targets of read-only p95 below 150 ms, cancellation acknowledgement under one second, no duplicate effects, configured read bounds and no growing tasks after 100 completed fixture runs. Retain 250 ms cold-paint investigation trigger. For relative metrics, compare at least two interleaved baseline/candidate runs on this host with the same endpoints and warmed state. Publish effect size, p50/p95 and range. A change should improve the affected user wait beyond baseline variation without shifting it into first use, worsening error recovery, or increasing idle reads. Compare bundle bytes to 76,756/8,439 and resource counts to the stable 100-cycle census. Treat counts, bytes and times as review baselines. Set a new release budget only after the improvement reproduces. [Original performance gates](PROJECT_MASTER_PLAN.md#27-performance-optimization-strategy)

The ten subdivisions and specific rollback decisions are in the plan. Start with 8.02 attribution. Evaluate the notice decision separately. Optimize database or indexing work only for a workload that needs it. Final integrated verification repeats startup, under-load cancellation, closed-owner behavior, resource cleanup, accessibility and crash recovery. Existing native accessibility checks, historical lint debt and Phase 10 P04.03 retain their gates. [Subdivision plan](PHASE8_PERFORMANCE_MASTER_PLAN.md)

## Verification

The complete backend suite passed **509 tests** with the existing optional Matrix skip. Separate task monitoring (6), onboarding and notices (10), and crash recovery (5) passed. The notification suite independently observed an unattended delay of 14.13 s and exercised 1,024 transitions. Frontend command (3) and window (7) unit tests passed. The production frontend and bridge built, and the bundle analyzer verified the exact dist bytes. Python compilation, benchmark lint, repository critical lint and Git whitespace checks passed. All 27 full-repository lint findings match the inherited Phase 6 file, line and rule in the Phase 7 ledger. The branch still points to the original Phase 7 commit. Changes are confined to audit utilities, receipts and documentation. [Verification receipt](docs/performance/phase-8.01/verification.json) · [Reproduction instructions](docs/performance/phase-8.01/README.md)

## Interview preparation

| Concept | How to explain it using this application |
|---|---|
| Latency versus throughput | A person waits for one run's completion. A 384-admission workload measures how many runs the system can finish over time. A longer queue can keep the worker busy while increasing individual wait. |
| Mean, median, p95 | Median describes the middle interaction. Mean includes every delay and moves with slow retries. The nearest-rank p95 of 20 starts is the 19th ordered start. With six observations it is the slowest. |
| Cold and warm start | New Chrome and new Python must initialize. A warm Files switch reuses the shell and modules already in memory. Compare equivalent endpoints. |
| CPU-bound and I/O-bound | Evaluating modules consumes CPU time. File access and SQLite commits may wait on storage or locks. Wall time alone cannot distinguish them. |
| Event-loop blocking | If a synchronous file operation occupies the event-loop thread, even a cheap health request can arrive late. Probe scheduler wakeups alongside the operation. |
| Database indexing | Ordered run and message indexes let SQLite locate the latest page without walking every old message. Index maintenance costs writes and space. |
| Query optimization | EXPLAIN revealed a second candidate pass for the exact memory count. Measure its cost and preserve Unicode and visibility semantics before redesigning it. |
| Browser rendering | The backend can finish before React commits, Chrome recalculates layout and a frame is presented. Plain HTML also has a presentation cost. |
| Lazy loading | Dynamic imports reduce the entry payload and move a cost to first use. Measure a user's first Files click as well as startup. |
| Memoization | Reuse a calculation when its inputs are unchanged. Hundreds of tiny Icon renders can cost less than a handful of expensive shell renders. |
| Caching | Warm OS pages and cached UI modules reduce repeated work. A cached passage must still match the current document version. |
| Memory leaks | A steadily growing collection of closed-window listeners would be evidence of retention. Stable listener counts plus a small heap rise warrant longer observation. |
| Garbage collection | Chrome reclaims unreachable objects at variable times. Matched-view post-GC heap and process private memory answer different questions. |
| Backpressure | The 17th submission while a batch held 16 jobs received an overload response. Bounded admission protects the laptop from an unbounded queue. |
| Connection pooling | Reusing an HTTP connection avoids repeated setup. Pooling SQLite connections would introduce ownership, rollback and shutdown responsibilities. |
| Concurrency and parallelism | Several requests can wait concurrently. The application deliberately runs one model turn at a time to control memory and ordering. |
| Performance and correctness | Skipping source revalidation or acknowledging cancellation before safe cleanup can make a benchmark faster while making the answer or durable action wrong. |

## Phase 8.02 · Rejected startup experiment, 1 January 2027

The historical 8.01 measurement used an injected provider. Before changing production, 20 fresh runs reproduced 777.3 ms median server import, 999.4 ms through authenticated health, 2.51 ms runtime activation, 64.15 MB working set and 50.40 MB private memory. The original 8.01 figures above remain the historical reference.

In a separate configured desktop workflow using the real factory, a user with no provider selected could browse sooner if the OpenAI adapter import followed validation. Across two alternating 20-pair series, launch through a verified file listing fell from 2,607 to 1,472 ms. Selecting the provider from Settings then took 1,154 ms versus 32 ms. The launch-to-provider-enabled read changed by less than 1% pooled, with opposite directions in the two series. A broken SDK also changed the visible health result. The candidate was rejected. Its faster startup and lower pre-activation memory are experimental measurements and confer no new production baseline. [Raw data and distributions](docs/performance/phase-8.02/README.md) · [Acceptance and regression evidence](docs/performance/phase-8.02/ACCEPTANCE.md)

## Phase 8.03 · File Explorer first use, 1 January 2027

The historical 416 ms production cold paint, 524 ms plain HTML cold paint, 64 ms DOM attachment, 430 ms driver-to-Files control and 25 ms warm application readiness remain the Phase 8.01 reference. An independent baseline measured 544 ms production cold paint, 712 ms control paint, 72.9 ms DOM attachment, 495.4 ms first Files control and 25.05 ms warm application readiness. Browser/process launch and presentation vary across runs.

Each of two alternating series compared 20 fresh browsers per build on the same 50-file directory. First usable row medians were 367.7 → 71.2 ms and 369.5 → 75.6 ms. Second open stayed around 6–7 ms. Entry JS went from 76,756 to 76,892 bytes gzip, and CSS stayed at 8,439 bytes. The original SDK path remains the runtime baseline. The local Files component loader was the only performance candidate implemented. [Detailed results and limitations](docs/performance/phase-8.03/README.md) · [Machine-readable paired effects](docs/performance/phase-8.03/comparison.json)

## Phase 8.04–8.06 qualified workloads · 1 January 2027

On the 1,000-member Files fixture the paired median fell from 120.164 to 47.390 ms and from 131.759 to 58.910 ms. A 10,000-memory zero-hit search fell from 42.112 to 24.026 ms at p95. The 64-memory control showed small mixed differences. Two unchanged full-page workloads kept equivalent writer and task-page budgets. The dedicated mixed backend used 84.5–85.8 MB working set and closed 180/180 connections over 1,000 cycles. Browser post-GC retained DOM/listeners were flat from 250 through 1,000 cycles; heap rose from 6.47 to 7.29 MB in that interval. Measurements used isolated fixtures. Earlier live results, manual accessibility work and P04.03 retain their original scopes. [Combined methods, results and limitations](PHASE8_BACKEND_DATABASE_RESOURCE_REPORT.md)

## Phase 8.07–8.09 offline measurements · 2 January 2027

A visible saved-run watcher reduced median commit-to-badge delivery from 9,932.99 to 24.99 ms at three matched heartbeat offsets. Both builds made one visible idle health read per 16 seconds and zero hidden reads. A 1,000-cycle recheck found 305,980 additional post-GC bytes after cycle 500, with stable late DOM and listener counts. In 30 reset pairs, dense changed-file index transactions measured 52.540 → 48.792 ms median. The original and revised passage rankings were identical across all frozen retrieval workloads. A 46-message constrained context fit measured 0.398 → 0.123 ms with identical retained messages and byte estimates. The deterministic final 30-read orchestration p95 was 62.701 ms. See the report for non-improving controls and measurement boundaries. [Batch report](PHASE8_AI_RETRIEVAL_NOTIFICATION_REPORT.md)

## Integrated Phase 8 comparison

The immutable Phase 7 baseline is `352747780fe7b05505c665f729536e5b795ddc22`. A separate 20-pair full-stack experiment measured first Files row at 368.65 → 76.95 ms median and first cited source at 438.50 → 167.85 ms. The first palette-to-Files workflow remained near 1.28 seconds. Preserve these as separate dated runs alongside earlier results. [Matched distributions](docs/performance/phase-8.10/comparison.json) · [Methods and limits](PHASE8_INDEPENDENT_REVIEW.md)
