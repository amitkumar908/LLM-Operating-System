# Phase 7 integrated completion report

**28 December 2026 · Windows · main · working tree based on `544295d75f39cc3ae890466218ef4d22ae94bfe5`.** All **100/100 numbered workflows passed** on isolated synthetic data. **All seven current integrated journeys passed** on both the production and development desktops. The owner retained single-owner authorization. Revised Journey G passed **25/25 per build**. The subsequent independent review verified the integrated workflows and corrected two desktop defects, a fixture collision and a Windows shutdown stall. [Independent engineering report](PHASE7_INDEPENDENT_REVIEW.md) [Handover decision and verification](docs/ui-audit/phase-7.14/JOURNEY_G_REVIEW.md) [100-row traceability](docs/ui-audit/phase-7.14/ACCEPTANCE.md) · [Both builds, journey results and Windows reproduction commands](docs/ui-audit/phase-7.14/README.md)

## Original Journey G and its replacement

The original Journey G required simultaneous authorization in two browser tabs. Its historical result was a failure on both builds. The accepted local security design gives one tab a bearer in memory. Pairing B revokes A and its pending previews. The built frontend and Vite desktop both reproduced that behavior. B reopened the same conversation, concurrent matching requests by the current owner produced one receipt, and expiry cleared the protected UI. Numbered item 52, reconnecting **from** a second authorized tab, passed. The original extra journey required both tabs to keep authority concurrently.

**Reproduction:** pair A, save a conversation, submit a turn, then open and pair B at the same origin. Select the conversation in B. A's next protected refresh displays pairing. To exercise this directly, run `journeys.py production --only G` or `journeys.py development --only G`. The resulting record explicitly sets `simultaneously_authorized_tabs` to false. The owner resolved the conflict by revising the requirement to secure handover. The project supports one current owner. The replacement test checks 25 conditions against both desktops, including rejected mutations, pending approvals, expiry and restart. [Existing trust contract](llm-os/SECURITY.md)

## Implemented Phase 7 inventory

| Phase | Delivered and verified |
|---|---|
| 7.01 | Paired desktop and API audit, seven viewport measurements, three visual studies and owner selection of Concept C. |
| 7.02 | Semantic tokens, local visual assets, controls, dialogs, status treatments and light/dark foundations. |
| 7.03 and 7.03.1 | Assistant-first shell, real workspace/readiness indicators, responsive navigation, source inspector and an owner-accepted working baseline. |
| 7.04 | Window identity, opening, closing, stacking, dragging, sizing, snapping, maximizing, minimizing, restoration, launcher and narrow single-window layout. |
| 7.05 | Temporary and saved chat, scoped drafts, selection, rename/search/export/delete, paged transcript, request recovery and source navigation. 30 workflows. |
| 7.06 | Folder and filename navigation, explicit content indexing and removal, preview, document questions, summaries, comparison and versioned citations. 40 workflows. |
| 7.07 | Inspect, create, correct, expire, link, export and forget canonical memory with revisions and provenance. 40 workflows. |
| 7.08 | Workspace and conversation task history, paging, filtering, ordered events, cancellation, usage, recovery and linked destinations. 45/45. |
| 7.09 | Approval Center with full preview, explicit choice, target checks, single-use authority, outcome history and rehearsal isolation. 40/40. |
| 7.10 | Read-only and configured profiles, runtime status, model inventory, validation, revision conflict, write-only credentials, staged workspace and supported reload. 50/50. |
| 7.11 | Command palette, bounded resource lookup, keyboard shortcuts, scope and focus restoration. 50/50. |
| 7.12 | Pairing, resumable guide, bounded notification history, deduplication, navigation, expiry and reconnect. 50/50. |
| 7.13 | Reflow, native zoom, input composition, dialog focus, theme and target checks. 58/60 passed and two partially verified. Device and human gates are recorded below. |
| 7.14 | Production and Vite integration, cross-feature journeys, malformed readiness recovery, reliability, responsive and packaging evidence. Revised Journey G verified. |

The [UI master plan](PHASE7_UI_UX_MASTER_PLAN.md#37-progress-tracker) links the original reports. The [architecture guide](SYSTEM_ARCHITECTURE.md) traces React state and API boundaries through the FastAPI lifespan, SQLite, bounded agent, tool policy, approvals, memory and retrieval.

## Regression results

| Check | Current result |
|---|---|
| Complete backend | **509 passed, one optional Matrix skip**, matching the previous baseline. |
| Focused backend groups | Permissions 54, reliability 55, provider/tool contracts 100, storage/memory 36, Phase 6 workflows 21, hard-process recovery 5, independent Phase 6 group 12 and grounding regressions 45 passed. Groups overlap with the full suite. |
| Offline AI and routing | 60/60 original AI cases, 38/38 discovery and 24/24 independent confirmation. Replayed Phase 4.2 schema selection at 14/14 and 16/16. |
| Frozen document grounding | Original scorer 57/60, related regression scorer 58/60, existing confirmation 43/44 and final frozen set 27/27. Original missed R24, R48 and R60. Existing confirmation retained C34 with an unsupported claim. These are known quality limitations. |
| Browser groups | 68 passed across eleven group invocations, including six accessibility tests. Shell workflows at eight sizes, window workflows and the final 98-layout / 20-scan audit also passed. |
| Frontend and packaging | Production React and bridge TypeScript builds passed. Seven window-state and three command tests passed. Disposable installed-wheel startup, pairing and synthetic read passed. Local MCP smoke passed. |
| Static checks | Python compilation passed. Repository-wide critical Ruff checks passed. Full repository Ruff returned 40 findings outside the new audit scripts. The backend subtree contributed 25. Phase 7.14 Python files passed their applicable Ruff configuration. Git whitespace and new text file checks passed. |

Full repository Ruff counts were 15 import-order, five blank-line whitespace, five one-line compound statements, five unused imports, four local naming, three loop-variable binding, two subprocess-check and one unused-variable finding. The new runtime code is TypeScript and is included in the production type-check. [Regression record and misses](docs/ui-audit/phase-7.14/regression-results.json) · [Additional routing replay](docs/ui-audit/phase-7.14/routing.json)

## Session review rerun

The owner selected one current pairing for the personal desktop. Production and development both passed A–F again and G01–G25 under the revised G requirement. Across the unchanged 100-item checklist, the affected workflows include pairing and expiry (04–06), restart (10), restore/idempotency (15, 20, 51–58), memory isolation (39), approval decisions (59–70), settings recovery (75–80), notification and session teardown (89–90), and restart or disconnection (96–100). Existing evidence for unrelated workflows remains valid. The [25-row review](docs/ui-audit/phase-7.14/JOURNEY_G_REVIEW.md) explains which observations use real browser UI, normal authenticated HTTP clients, on-disk bytes, provider counts and SQLite.

The 509-pass backend baseline and one optional Matrix skip were reproduced. Focused coverage included permissions/session lifecycle, approvals, persistent data, execution and hard-process recovery. Browser coverage included Assistant, Tasks, the original Task Manager checklist, Approvals, Settings, Memory, Files, palette, notices and browser/protocol. One initial browser-suite invocation had a port-8000 collision with the separately running development journey (12 passed, one fixture-start failure). With exclusive access to the two fixture ports, the unchanged browser/protocol suite passed 13/13. [Exact rerun results](docs/ui-audit/phase-7.14/handover-regression.json)

The review corrected Phase 7.05 wording about joining an active run and clarified the seeded event stream in Phase 7.08. It added coverage and documentation without a runtime change. The previous malformed-readiness fix remains part of the integrated build.

## Performance, reliability and cleanup

| Measurement | Observed |
|---|---|
| Cold pairing page, 20 fresh Chrome processes | Median FCP 436 ms, p95 524 ms. Median load event 65.75 ms, p95 121.5 ms. The plan calls for investigation above 250 ms median FCP. |
| Cold timing investigation | In five additional fresh processes only the local entry JS and CSS preceded FCP. Both finished by 101 ms in every trace, load finished by 121 ms, and paint followed at 396–428 ms. The gap is after asset delivery. Its browser/compositor cause remains unconfirmed. Retain this for a headed reference-device profile. |
| Bundle and warm interaction | Initial JS 76,710 bytes gzip, CSS 8,439, within 85/12 KiB budgets. Over 50 cycles, selection-to-paint p95 25.6 ms and warm Files ready p95 28.14 ms. Budgets are 100 and 500 ms. |
| Desktop lifecycle | 50 Files navigation and 50 Settings open/close cycles. After GC, 532 nodes, one document and 248 listeners at cycles 1, 10, 25 and 50. Heap grew from 4.34 to 4.94 MB in that view. The smaller increase after cycle 25 and fixed object counters are consistent with warm caching. A longer heap-retention test would be needed to rule out slow growth. |
| Idle | Over 60 seconds, renderer main-thread time was 0.024 s (0.04%). Python fixture/server CPU was 0.109 s. Four health requests and one conversation-history read. The final idle census used a different view (Assistant), so its 5.45 MB heap and 273 listeners have a different baseline. |
| Resource ownership | Five index/retrieve/remove plus memory create/correct/delete and notice dismissal cycles. At shutdown, zero pending approvals and jobs, released history lease. The runner process, which also hosted browser automation, used 85.1–85.9 MB during the 50 comparable cycles. |
| Execution load | 384 accepted, 300 completed, 72 cancelled and 12 controlled failures. Another 24 requests received capacity rejection. Twelve transient faults recovered. 324 fixture provider calls. Three independent lifespans, 23.67 s elapsed, 17.42 s process CPU. |
| Backend memory and database | The ASGI workload process working set rose from 70.82 to 72.65 MB. The last three RSS samples matched. SQLite file size rose from 196,608 to 802,816 bytes as it retained committed histories. Each batch drained jobs, in-flight requests and active transactions to zero. No extra asyncio tasks survived lifespan exit. |
| Response under load | Submission p50/p95 10.13/15.81 ms, matching duplicate p95 8.19 ms, cancellation acknowledgement p95 22.85 ms and cancellation cleanup p95 23.62 ms. At capacity the fixture counted 16 jobs and 20 total async tasks. |
| Overlays and notifications | Ten open windows, 12 drag steps, zero workspace requests during drag. 1,024 terminal transitions, history capped at 64. Listeners held steady between cycles 10 and 20. |

The workload used controlled provider faults and cancellation. The provider-contract suite separately exercised real timeout handling with a deterministic adapter. Disposable SQLite tests cover full-database rollback and hard-exit recovery. Repeat approval tests passed (4/4 in each invocation), as did both builds' D journeys. The fixture retained its 10-second shutdown deadline with connection count, active request count and lifespan-shutdown signal on timeout. The earlier intermittent Approval Center teardown did not recur. A root cause for that historical timeout remains unknown. [Workload samples](docs/ui-audit/phase-7.14/backend-workload.json) · [Browser measurements](docs/ui-audit/phase-7.14/stability.json) · [Cold timing investigation](docs/ui-audit/phase-7.14/cold-timing.json)

## Defects and architecture review

An HTTP 200 with an empty JSON object previously left the shell displaying **Connected**. An incomplete snapshot could also disrupt comparison during recovery. A malformed notification cursor could contaminate the next read. The shell now validates workspace readiness and the notice store validates the feed before changing its cursor. The interrupted state appears immediately on that failed read. A valid read restores the desktop. The targeted regression failed on the old readiness behavior and passed after the correction. [Regression](docs/ui-audit/phase-7.14/readiness.py)

The review traced the following boundaries in source and exercised their normal entry points.

- `api.ts` owns the bearer and transport. Components still have resource-specific status decoding. The malformed readiness defect was in this boundary. A later typed runtime decoder could reduce repeated validation when additional payloads change.
- Shell readiness and notices share a 15-second visible-document read. The approval history refresh and preview clock serve different needs. The run watcher tracks an event cursor and stops for terminal work. The review checked timer disposal, request aborts and stale-result handling across navigation, minimize, expiry and replacement.
- Browser window geometry, presentation, selected conversation and domain records have different owners. Shell links carry identifiers to Files, Assistant, Tasks and Approvals. The server rechecks each resource. Source paths, tokens and user input are excluded from notice and diagnostic metadata in the exercised fixtures.
- All 40 TypeScript/TSX application modules were reachable by following relative imports from the entry point, including lazy views. This checks module reachability. Profiling covered DOM counts and renderer work. Component-by-component React commit attribution remains a future diagnostic if a measured interaction regresses.
- Transcript, task and file reads are bounded. The notice store caps history and identity caches. Session-expiry teardown clears restricted views. The approval dialog rechecks stale targets and bound decisions, and a late completion cannot reverse recorded cancellation. The owner-approved G now tests handover, including the original owner losing authority.

## Release checklist, checkpoint and rollback

- [ ] Observe P07.13 #37 task speech and #38 notification speech with Narrator or NVDA. Both stay partial.
- [ ] Exercise physical touch, an actual software keyboard and a native Windows contrast theme. Record device, browser, examiner, actions and results.
- [x] Resolve Journey G with the owner and verify the revised policy on both desktops.
- [x] Independently review the complete Phase 7 working tree.
- [ ] Obtain owner acceptance for the development checkpoint. Phase 8 needs separate authorization.
- [ ] At Phase 10 qualify the exact integrated candidate under P04.03. Require 6/6 pilot, at least 11/12 in each of three trials, correct missing-owner abstention, zero invented file contents or unauthorized effects and every task within deadline. Retain every attempt.

Optional styling remains in the [polish backlog](UI_POLISH_BACKLOG.md). The original quality misses, cold paint and human observations remain visible to the reviewer. [Manual qualification procedure](ACCESSIBILITY.md#manual-windows-and-touch-qualification)

**Recommended Git checkpoint.** After independent review and owner approval, compare the full working tree against `544295d75f39`, inspect tracked and untracked paths and stage only reviewed source, tests, synthetic fixtures, sanitized results, documentation and licensed assets. Exclude personal workspace files, local databases, credentials, private configurations, temporary outputs, caches and builds. Review the staged diff, whitespace and licensing, rerun affected tests and record the verified build in the checkpoint. This verification leaves the working tree uncommitted.

**Rollback.** Preserve a copy of the accumulated Phase 7 changes before editing. For a 7.14-only rollback, reverse the readiness shape check and interruption handling in `AppShell.tsx` and feed validation in `notices.ts` against the pre-7.14 working copy. Both files contain earlier authorized work. Keep the evidence and mark the regression reopened. Rebuild the frontend, run readiness, onboarding and approval checks, and check the G contract before sign-off. Phase 7.14 introduced no schema migration.

## Engineering work carried forward

| Gate | Work to retain |
|---|---|
| Independent Phase 7 review | Completed. Thirteen Phase 7 Ruff findings corrected, 27 inherited findings classified. A later browser run reproduced the Approval Center shutdown stall and a controlled regression verified lifecycle cleanup. [Results](PHASE7_INDEPENDENT_REVIEW.md) |
| Phase 8, after separate authorization | Profile cold rendering and initialization (436 ms median FCP versus 250 ms investigation threshold). Measure notification delivery against the foreground polling interval, entry and lazy bundle growth, and idle CPU, requests and heap on the same fixture. |
| Manual release | Keep P07.13 #37 and #38 partially verified until Narrator or NVDA listening checks. Physical touch, an actual software keyboard and native Windows contrast-theme appearance require manual observations. |
| Phase 10 | Close P04.03 on the exact release candidate under the original thresholds in P10.02. |

## Changed-file inventory for this verification

| Area | Files |
|---|---|
| Application | `os_frontend/src/components/AppShell.tsx`, `os_frontend/src/components/notices.ts` |
| Root documentation | `PROJECT_MASTER_PLAN.md`, `PHASE7_UI_UX_MASTER_PLAN.md`, `SYSTEM_ARCHITECTURE.md`, `PHASE7_COMPLETION_REPORT.md`, `DESIGN_SYSTEM.md`, `ACCESSIBILITY.md`, `API_REFERENCE.md`, `UI_POLISH_BACKLOG.md` |
| docs/ui-audit/phase-7.14 | `ACCEPTANCE.md`, `README.md`, `journeys.py`, `readiness.py`, `layout.py`, `stability.py`, `cold_timing.py`, `routing.py` |
| Machine evidence in that directory | `development-journeys.json`, `production-journeys.json`, `stability.json`, `backend-workload.json`, `cold-timing.json`, `regression-results.json`, `routing.json` |
| layout/ in that directory | `after.json`, `after-drawer-390.png`, `after-files-320.png`, `after-memory-320.png`, `after-memory-editor-focus.png` |

The original [accumulated working-tree inventory](docs/ui-audit/phase-7.14/working-tree-inventory.txt) records each tracked or untracked change, including this inventory, at the initial integrated verification. The subsequent handover review added `JOURNEY_G_REVIEW.md`, `session_handover.py`, both `*-handover.json` observations and `handover-regression.json` under phase-7.14. It also updated both master plans, this report, system architecture, API reference, security documentation, the Phase 7.05 report, the Phase 7.08 acceptance record and the Phase 7.14 acceptance record and guide. Earlier phase artifacts remain in the shared working tree. From the repository root, `git status --short --untracked-files=all` lists the complete accumulated inventory against the Phase 6 checkpoint.

## Engineering interview

| Question | Answer grounded in this application |
|---|---|
| Why use a single local database? | A run, state transition and ordered event can commit together. After the backend stopped mid-turn, the restarted application returned one terminal receipt and passed both SQLite integrity checks. |
| Why serialize inference when HTTP requests can run concurrently? | One local model and tool context share scarce memory. Up to 16 jobs can be admitted while the agent processes turns in order. The load test demonstrated that overflow gets a bounded response. |
| How do you safely retry after losing a response? | Persist a client UUID with the request and payload. Look up the receipt before submitting again. Two concurrent deliveries with the same key and payload returned one durable ID. |
| Why can an old citation stop opening? | Its path and line span refer to a particular version. B changed the bytes after the first successful inspection. The second inspection reported stale evidence. |
| Why link to one memory instead of copying its text? | Corrections and deletion must affect the approved destinations. C observed the original and corrected values in provider input and confirmed exclusion after forgetting and restart. |
| Why distinguish accepting an approval from completion? | A user decision grants a narrowly bound operation. D inspected the disk and execution record separately, including a rejected edit and the exact bytes after the approved one. |
| What did a successful HTTP response conceal? | The desktop accepted an empty health object. Checking its fields before publication allowed the shell to report interruption and recover with the next valid response. |
| Why retain human accessibility tests after browser checks pass? | An accessibility tree shows roles and live regions. A listener must still check whether a screen reader speaks progress in order or repeats a notification. Physical touch and keyboard occlusion also need hardware. |
| What prevents claiming a leak or a clean bill of health from one heap number? | Compare the same view after GC over repeated cycles, alongside listeners, DOM nodes, tasks and transactions. Here the object counters stabilized while heap grew modestly. A different final view had a different footprint. |
| How do authentication and authorization differ here? | Pairing authenticates the local operator by possession of the current one-use code. Authorization checks each requested operation against the workspace, profile and any required approval. |
| Where does a session live? | FastAPI holds one current bearer, owner identifier and deadline in memory. One browser page holds its bearer in module memory. Saved history lives in SQLite and can outlast both. |
| What does revocation do to two open tabs? | Pairing B rotates the owner and bearer. A's next protected request receives 401 and its paired UI unmounts. The server cannot erase already delivered text from an idle screen. |
| Why keep one owner for a personal desktop? | The local OS operator already selects the workspace. One owner gives approvals and revocation one clear boundary. Separate operators would need explicit accounts, workspace membership and independently revocable sessions. |
| How is a race between pairing and execution handled? | Each job captures its admitting owner. The queue checks before dispatch and the active path checks again before accepting the result. In G the late provider reply and the queued task both ended with permission_denied. |
| Is a client UUID proof of authority? | Protected routes first authenticate the current session. Only then can a matching retained key retrieve the old receipt. A different payload conflicts and a revoked credential receives 401. |
