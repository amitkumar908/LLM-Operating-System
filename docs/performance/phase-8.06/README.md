# Resource lifecycle study

A paired desktop session retains drafts, notifications and durable conversation history. A navigation or unmount should release view-specific subscriptions, DOM references and preview requests. The backend lifespan owns worker tasks, the provider, MCP exit stack and the history lease. Shutdown must drain outstanding transactions and close connections.

The prior 100-cycle observation left open whether post-GC growth continued. Compare the same warm Desktop screen after 0, 10, 50, 100, 250, 500 and 1,000 Files round trips. Repeat in a fresh browser with explicit diagnostic GC and separate Python allocation tracing. Add full mixed workflows every 200 cycles. Measure reachable resources before deciding whether to change production lifetimes.

## Resource ownership

| Resource | Owner and lifetime | Release and verification |
|---|---|---|
| Inbound consumer, dispatcher and run jobs | Application lifespan and RunService from admission through terminal state | Shutdown joins or cancels work before closing dependencies. Review, recovery, cancellation and duplicate-retry tests exercise late results and slow work. |
| Provider and optional local MCP process | Runtime binding and lifespan exit stacks | Connector failure removes tools. Re-enable launches a new approved child. The optional MCP test uses the project offline install harness and verifies teardown. |
| SQLite connection, transaction and workspace lease | A transaction owns its connection. The session owns its workspace lease. | Context managers close on success and error. Shutdown waits for active transactions. The separate-process study counts actual opens and closes. |
| HTTP sockets and asynchronous tasks | Uvicorn loop and browser context | Checkpoints record live connections and loop tasks. Closing the browser and server leaves zero connections, jobs and pending operations. |
| Health polling, network requests and listeners | Shell effect owns a 15-second refresh interval and AbortController. Preview, Files, palette and task views own their fetch controllers and listeners. | Unmount/owner change aborts view requests and clears timers. Visibility/online events handle resume. Checkpoints show one warm shell interval; the integrated handover and disconnect suites exercise failure transitions. |
| Windows, drafts and history | Window store owns live windows. The conversation owns durable messages, pending identities and scoped draft state. | Exercise open/minimize/restore/close, switching and older-page load; persisted rows remain intentional user data. |
| Notifications | Paired owner notice store, bounded to 64 entries | Append/merge trims excess records. Dismissal and session handover are exercised separately. |

## Long-session observations

Each run warmed the app, then visited Files and returned to Desktop 1,000 times. Every 200 cycles it also switched between 50- and 1,000-message archives, loaded older messages, previewed a file, edited and removed a synthetic memory, monitored Tasks and Approvals, opened the palette, dismissed a notice if present, and minimized, restored and closed a Settings window. Evidence, task cancellation, disconnect, expiry and approval details are exercised by the companion browser groups. The first mixed repetition changes bounded visible notification state (711 to 720 attached elements). The late checkpoints compare the same 720-element Desktop.

| Cycle | Natural heap, bytes | Natural browser working set, bytes | Independent forced-GC heap, bytes | Post-GC nodes / listeners |
|---:|---:|---:|---:|---:|
| 0 | 11,191,928 | 524,627,968 | 5,456,604 | 1,325 / 329 |
| 10 | 10,596,504 | 531,046,400 | 5,625,616 | 1,325 / 329 |
| 50 | 10,584,052 | 556,654,592 | 5,785,872 | 1,325 / 329 |
| 100 | 8,033,000 | 568,066,048 | 5,907,344 | 1,325 / 329 |
| 250 | 18,589,836 | 589,385,728 | 6,470,116 | 1,341 / 332 |
| 500 | 21,036,952 | 596,033,536 | 7,035,652 | 1,341 / 332 |
| 1,000 | 19,587,908 | 631,787,520 | 7,285,076 | 1,341 / 332 |

The final 500 cycles added 249,424 post-GC bytes (3.5%). The browser-native click control reached 7,141,252 bytes at 1,000, with 1,338 nodes, 332 listeners, one interval and zero detached roots. Discarding console entries did not lower that heap. The separate profiler run includes diagnostic GC, allocation tracing and a final heap snapshot. Ordinary runtime does not invoke periodic GC. These series establish stable late DOM and listener counts and slower heap growth; they do not establish a permanent heap plateau.

A navigation-only standalone backend remained at 66,822,144 private bytes at every checkpoint, with 314 → 307 live handles and 6/6 SQLite connections closed at shutdown. This fixture keeps Files mounted and warm; 1,000 navigation cycles do not imply 1,000 directory HTTP requests. The subprocess workload below separates the heavier mixed interactions as well. Runtime acceptance uses actual ownership counters, not an arbitrary process-memory ceiling.

**Decision: retain existing product lifetimes.** The dedicated backend repeated the same mixed interactions with the driver in a separate process. Working set changed from 84,529,152 to 85,762,048 bytes and private bytes from 67,162,112 to 68,194,304. Handles fell from 307 to 282, and driver handles moved from 279 to 282. All 180 actual SQLite connections closed. At shutdown the backend had 245 handles, one thread, zero jobs, zero active transactions, zero tasks and no lease. The combined driver/profiler handle slope was not reproduced in the isolated backend. Exact attribution of every diagnostic handle is unavailable. Reject periodic GC and speculative eviction because the identified product owners drain correctly and the evidence does not identify an unbounded application resource.

The optional MCP smoke initially ran in the core-only interpreter and lacked the optional module. The project offline install entry point supplied the optional extra in a disposable environment, then passed the real child failure, re-enable and teardown check. Both receipts are retained. The benchmark-only Windows handle probe also required a pointer-width process pseudohandle. [Mixed backend isolation](mixed-processes.json) · [Navigation-only isolation](separate-processes.json) · [Natural session](natural-lifecycle.json) · [Profiled session](profiled-lifecycle.json) · [Browser-native control](control-lifecycle.json) · [Optional MCP recheck](checks-mcp.json)

To repeat either subprocess control from the repository root, run the project Python with `-I -X utf8 docs/performance/phase-8.06/processes.py`, then repeat with the argument `mixed`. For the memory budget and the remaining qualifications see the combined report.

The final combined suite passed all 35 commands. The retained Files improvement measured 366.75 → 69.60 and 366.80 → 68.10 ms median in the two 20-pair browser comparisons. The final orchestration p95 was 70.074 ms. See the [combined report](../../../PHASE8_BACKEND_DATABASE_RESOURCE_REPORT.md) for the full regression and inventory.
