# Phase 7 independent engineering review

28 December 2026 · Windows 11 x64 · private development checkpoint review

## Executive summary

The reviewed implementation is ready for an owner-authorized private development checkpoint. Four observed failures warranted engineering changes. Two affected the desktop, one affected simultaneous development fixtures, and one could prevent shutdown from reaching database cleanup on Windows. The independent regression file covers all four. The 100 numbered integration requirements retain their automated fixture scope. The single-owner handover replaces the superseded simultaneous-owner requirement. The review provides a development-checkpoint decision below. Human accessibility observations and exact-candidate live model qualification remain release requirements.

## Baseline and scope

The review began on `main` at Phase 6 commit `544295d75f39cc3ae890466218ef4d22ae94bfe5`. The index was empty of changes. Against HEAD there were 51 modified tracked files, one deletion and 244 untracked files. The baseline lists each path, status and SHA-256 of its working bytes where present. It includes the names of relevant ignored directories. Raw local profiles and databases were outside the review. [Starting inventory](docs/ui-audit/phase-7-review/baseline.json)

The review covered the accumulated 7.01–7.14 source, including untracked components, tests, reports and assets. I reconciled the two plans and completion report with the architecture, API, database, memory, execution, design, accessibility, security, AI/retrieval/reliability and release documents. I followed the 100 numbered acceptance rows to their browser, protocol, backend or workload checks. Their denominators differ from pytest counts. I kept the superseded two-owner scenario and the original frozen evaluation results. [Integrated traceability](docs/ui-audit/phase-7.14/ACCEPTANCE.md) · [Owner decision and 25 conditions](docs/ui-audit/phase-7.14/JOURNEY_G_REVIEW.md)

## Architecture assessment

| Boundary | Implementation and review |
|---|---|
| Presentation | React mounts the paired shell after authentication. AppShell owns navigation, links and app-level overlays. Zustand holds window geometry and settings state. WindowManager selects individual records. Dialogs and the shell manage focus and narrow layouts. `Suspense` covers loading lazy components. There is no general render-error boundary for a failed lazy chunk. Current tests exercise transport errors and stale resources. A chunk failure and recovery UI would merit a separate test before extending the shell. |
| Transport and state | `api.ts` holds the bearer in process memory, sends protected requests and signals expiry. The browser can persist presentation preferences and selected resource identifiers. Opening a stored identifier requires a fresh authorized lookup. Resource components handle errors locally. Runtime payload validation is distributed, so TypeScript alone cannot establish that a reply is well formed. |
| Updates and retries | The shell refreshes health and notices. Saved runs use durable identities and ordered event cursors. Effects stop polling or reject stale responses on dependency changes. Notification history and the identity cache are bounded. A response can repeat an item before the next cursor advances, which exposed R02. |
| API and execution | FastAPI route modules validate input. LocalAdmission checks the peer, host, origin and pairing. Route-level owner and workspace checks govern protected resources. The lifespan owns sessions, providers, dispatcher, bounded workers, timers and history. The run service persists admission and terminal transitions. Reload checks the settings revision and runtime activity before changing effective configuration. |
| Storage and tools | SQLite owns conversation, run, message, memory, approval and evidence records. Explicit write transactions protect related changes. Workspace checks also apply at execution time. A citation refers to a retrieved version and passage. Model output and a filename alone confer no permission or proof. |
| Maintainability | The shell coordinates many feature links. Individual feature modules repeat some loading, paging and response decoding. FileViewer's folder and index pagers had diverged. Reuse an abstraction when both paths share a demonstrated invariant. Keep ownership and cancellation explicit when refactoring. Tests should continue through the visible desktop and API, including deletion or owner replacement during an operation. |

## Feature assessment

| Surface | Independent evidence and limits |
|---|---|
| Shell and design system | Paired and unpaired startup, readiness loss, theme, active application and recoverable malformed health. Shell workflow across eight sizes, plus desktop measurements and local assets. Concept C and the prior visual selection remain owner decisions. |
| Windows | Identity, focus, move, resize, snap, maximize, minimize and restore across viewport changes. Seven state tests plus Chrome window workflows, zoom, outage and pending approval. |
| Assistant | Creation, transcript pagination, rename, search, export, deletion, drafts, cancellation, evidence navigation and lost-submit recovery through the Assistant group and journeys A/B/F. |
| Files | Nested browsing, bounded preview, filename/content search, rebuilding the index, summaries, comparisons and stale citations. Independent shrinking-index case verifies the final partial page. |
| Memory | Reviewed records, revision conflict, linking and selection, expiry/forget/export, cleanup and restart. Memory, persistence and integrated groups exercise both visible state and SQLite. |
| Tasks | Filters, conversations, ordering, pagination, live events, cancellation, usage, reconnect and retry through task groups. The new concurrent-receipt case checks one dispatch while Files and Assistant are visited. |
| Approvals | Preview and decision surfaces, expiry, current-owner validation, concurrency, repeated confirmation and real file effects through the approval suites, journey D and revised G. See the teardown investigation below. |
| Settings | Synthetic inventory, active versus saved settings, validation, write-only credential replacement, conflict, recovery, reload and diagnostics. Independent stale-reload/handover verifies the previous owner loses access and the current owner can apply the saved temperature. |
| Command Palette | Ranking, keyboard selection, bounded resource lookup, stale result handling, context permissions and focus. Three command tests and the real desktop group. |
| Onboarding and notices | First use, skip/resume, readiness, retention, navigation to a deleted record, reconnect and session changes. Independent duplicated-page reproduction and 1,024-transition workload. |
| Accessibility | Keyboard, focus, semantics, zoom, reflow, contrast probes and mixed-language/IME fixtures across the approved desktop. Screen-reader speech for 7.13 items 37 and 38 remains partial. Physical touch, an actual software keyboard and native Windows contrast-theme appearance require human observations. [Manual procedure](ACCESSIBILITY.md#manual-windows-and-touch-qualification) |

## Findings and corrections

| ID / severity | Component and reproduction | Expected and observed before correction | Cause, correction and evidence |
|---|---|---|---|
| R01 · Medium | `os_frontend/src/components/apps/FileViewer.tsx`. Index nine files, go to page two, independently rebuild the index with eight files, then refresh. | The remaining eight records should be reachable. The original view showed zero records and an empty-index message. | The folder path clamped offsets after a shrink. The index path omitted that step. It now selects a valid index page. The regression checks all eight rows and all nine unchanged files. Corrected. |
| R02 · Medium | `os_frontend/src/components/notices.ts`. Deliver a real receipt twice within one health page, then navigate after conversation deletion. | One event should create one notice. Two rows appeared for the same sequence. | Filtering compared every row only with the cursor from the previous response. The store now deduplicates each sequence within its own stream and still advances its cursor. The regression checks one notice, honest unavailable-resource feedback and reconnect. Corrected. |
| R03 · Medium | `llm-os/tests/smoke/phase2.py`, `dev_desktop.py`, `os_frontend/tests/dev-server.mjs`, integrated journey harness. Start two development fixtures. | Both should obtain independent listeners. The second fixed-port preflight failed with WinError 10048. | Vite and the fixture backend both used user-development ports. The test owns a bound backend socket and a Node HTTP listener on port zero, uses Vite's development middleware, redirects the actual proxy table and isolates its optimizer cache. The test sends HTTP to both instances and checks the first after the second exits. Secure handover runs against this proxy. Corrected. |
| R04 · Low | Open the demo, security and license links from the top-level README. | Three relative destinations were missing. | The README referred to paths outside the current layout. It now links to an actual desktop capture, `llm-os/SECURITY.md` and the original `llm-os/LICENSE`. Repository-relative link audit repeated. Corrected. |
| R05 · Low | Run Ruff across the candidate and compare paths with the Phase 6 tree. | The prior report's 40 findings could not all be assigned to inherited code. | Thirteen arose in Phase 7 audit scripts. Corrected imports and bound loop variables used by callback helpers. All 13 cleared. Twenty-seven findings in unchanged Phase 6 files remain documented. [Per-finding origin, line and classification](docs/ui-audit/phase-7-review/lint-baseline.json) |
| R06 · Low | Run `git check-ignore` on representative GGUF and safetensors files. | Both local model formats could enter the candidate as untracked files. | Added explicit model-weight patterns. Candidate contained no such weights. Existing synthetic fixtures remain available. Corrected. |
| R07 · Medium | Windows loopback server shutdown, `llm-os/nanobot/server.py` and `llm-os/tests/smoke/phase2.py`. Approve and reject a rehearsal edit in Chrome, then close it. Controlled reproduction holds a drained asyncio server's close notification. | The server should enter lifespan and release the history lease within the fixture deadline. The original browser invocation reported zero connections, zero requests, no lifespan shutdown and a locked temporary SQLite lease. A separate unmodified run passed 13/13. | The captured CPython Proactor callback raised WinError 10054 at socket shutdown, before its transport-detach call. Uvicorn waits for the listener to close before signaling lifespan. Its unbounded wait fits the observed failure. Configured Uvicorn's supported drain budget in the packaged CLI (30 s) and fixture (5 s). The existing 10 s fixture assertion remains. Uvicorn can cancel unfinished HTTP requests when this grace expires. The regression holds only the transport notification and requires all jobs, transactions and the SQLite lease to be released. Corrected within the tested lifecycle. |

The three original executable reproductions all failed against the incoming working tree in 16.48 s. The review added a snapshot/rollback test with 129 messages, an interrupted finish, a reusable backup, live deletion and duplicate request protection. Another test covers stale configuration, owner rotation and effective settings. A sixth holds a synthetic provider while concurrent identical submissions, rapid app switching, a changed then missing file and cancellation overlap. The seventh reproduces the missing transport-close notification while a completed record holds a live SQLite lease. Existing suites separately exercise expiry, interrupted HTTP responses, hard process death and approval replay. [Independent tests](docs/ui-audit/phase-7-review/independent.py)

## Security, database and reliability

Pairing rotates the in-memory bearer. The old tab loses access to protected state and decisions. Revised G checks both API responses and file effects. Browser forms, typed payloads and visible disabled controls supplement server checks. The scope is the project's authorized defensive fixtures, including redaction, safe rendering, workspace isolation and session cleanup. The tests do not qualify external integrations.

The persistence groups exercise legacy migration, repeat import, ordered messages, joins between memories and conversations, expiry, revision conflicts, deletion cascades and evidence versions. `History.tx` opens a connection for one transaction and closes it in a finally-protected lifetime. The new test faults a message batch inside a transaction, takes an SQLite backup, removes the live conversation and opens the backup. It verifies message count, retained memory, interrupted receipt identity, foreign keys and integrity. The hard-exit suite exercises restart with disposable databases.

The 384-admission workload produced 300 completed, 72 cancelled and 12 failed receipts. It also observed 24 overload responses and 324 provider invocations. The 24 workload samples had 16 jobs and 20 tasks at the loaded sampling point. Runner working set ranged from 70.78 to 72.98 MB. Admission p50/p95 was 12.33/18.64 ms. Cancellation acknowledgment p50/p95 was 15.34/24.28 ms. The queue delay was 565/995 ms. These observations apply to deterministic local fixtures and include database work.

## Learning and interview notes

| Concept | Example from this project |
|---|---|
| Architecture and React state | A window can close while a task keeps running. Zustand stores window state, the server owns execution and SQLite stores the receipt. |
| Frontend/backend communication | A lost submission response leaves the browser uncertain. The client can look up its durable request identity before attempting another effect. |
| Authentication, authorization and revocation | Pairing proves possession of the local code. A paired user still needs a workspace-scoped permission and a valid preview for an edit. Pairing another owner invalidates the previous bearer's authority. |
| Transactions and indexes | A failed final message cannot leave half a transcript because the batch commits together. SQLite indexes support bounded task-history pages without transferring thousands of rows into React. |
| Agent tools, retrieval and memory | A tool request is validated, authorized and bounded. Document answers retain retrieved source versions and passages. Explicitly retained memories have ownership and revision rules, separate from the transcript. |
| Events and idempotency | A reconnect can replay an event or submit the same request twice. Notice sequence deduplication prevents duplicate rows. A client request ID prevents duplicate execution. These are different responsibilities. |
| Races and cancellation | The available page count can change between navigation and refresh. A cancellation can arrive while a provider is answering. Revalidate the page or receipt against current authoritative state before publishing the result. |
| Crash recovery and resources | After a crash the next owner of the database recovers interrupted receipts. Closing tasks, HTTP clients, listeners and SQLite leases matters as much as marking the UI complete. |
| Bottlenecks and scale | Browser paint, SQLite writes and queue wait are measured separately. One owner, a bounded queue, short-lived connections and visible polling fit a local laptop. Multi-user authorization, distributed workers and sustained high concurrency require a different qualification. |

## Performance baseline and open engineering work

Windows 11 x64, Ryzen 7 5800HS, 16 GB, Chrome 159.0.8154.112, Python 3.12.16, Node 24.24.0. The production bundle was served on loopback. Runs used synthetic local records, headless Chrome, real HTTP and controlled provider adapters. Medians and nearest-rank p95 values refer only to their stated sample. Fresh browser processes do not clear the OS disk cache.

| Measurement | Sample and observation |
|---|---|
| Cold FCP | 20 new browser processes. Median **438 ms**, p95 **488 ms**, range **412–524 ms**. Original median 436 ms. The 250 ms investigation trigger remains exceeded. The navigation load event had median 63.8 ms, p95 126 ms. |
| Cold diagnosis | In five additional fresh app navigations FCP ranged from 404–432 ms, with the last returned resource by 105 ms. A separate alternating six-per-page control compared the real pairing page with text-only HTML on the same loopback server. Median DOM attachment / FCP was 90.8 / 570 ms for the app and 17.5 / 830 ms for the control. This exploratory comparison ran amid other tests. It shows a measurable initialization cost and substantial post-DOM delay even on plain HTML. Browser startup, renderer scheduling and host load are plausible contributors. Their individual contributions remain unknown. |
| Warm Files selection and readiness | 50 warmed switches. Selection through two animation frames 23.95/25.40 ms median/p95. The harness's combined switch-to-visible-record estimate was 26.45/28.19 ms. |
| Bundles | Initial JS 242.40 kB uncompressed, 76,756 bytes gzip with the measurement script. Initial CSS 34,790 bytes uncompressed and 8,439 bytes gzip. Across all JS chunks the build contains 375,731 uncompressed bytes. The build manifest and byte counts identify the exercised entry. Other app views load on demand. |
| Heap and idle | Forced-GC checkpoints on identical views after 1 and 50 cycles measured 4.34 and 4.95 MB. Both had 532 nodes, one document, 248 listeners, zero owned jobs and zero transactions. Runner RSS changed from 84.80 to 85.58 MB. In 60 idle seconds, renderer task time was 0.027 s and runner CPU time 0.094 s, with one transcript read and four health requests. Runner RSS includes the automation client. The backend workload above measures a separate process configuration. |
| Authenticated API reads | 20 round trips per route, including JSON decoding. The fixture had 80 files, 80 remembered records and 80 completed runs with 160 messages. First 20 messages 5.66/7.74 ms median/p95, file listing 18.96/22.26 ms, memory search 6.11/8.38 ms, task history 6.05/7.46 ms. These measurements stop before React renders. |
| Palette and notifications | The initial focused pass measured a 38.8 ms median palette open and a 263.3 ms debounced resource result. Ordinary unattended notification arrived in 14.02 s in a single observation. It shares a 15 s foreground heartbeat. Delivery latency depends on when completion falls within that interval. |
| Window management | In the 10-window test, 12 drag steps used 37.66 ms renderer task time with zero workspace requests. Across 28 viewport resizes the matrix recorded 56 layouts, 28.28 ms cumulative layout time, unchanged window-listener count (22). |

A second run on the final shutdown configuration, after the other review suites finished, measured **458 ms median cold FCP** over 20 fresh Chrome processes, p95 **604 ms**, range **404–616 ms**. Warm readiness was 25.4/26.6 ms median/p95. The four comparable checkpoints across 50 cycles all had 532 nodes and 248 listeners, and shutdown released the lease with zero pending operations or jobs. The quieter six-per-page diagnostic measured DOM attachment / FCP medians of 67.85 / 514 ms for the app and 13.85 / 650 ms for plain HTML. These independent samples reproduce the threshold miss and the large gap after content attachment. Neither capture establishes the operating system's exact paint scheduling cause.

**Phase 8 proposal, subject to owner authorization.** First trace Chrome foregrounding, first frame presentation and script evaluation under a quiet machine using paired, interleaved samples. Evaluate startup work and bundle splitting against those traces. Measure notification latency across several heartbeat positions alongside idle wakeups before changing polling. Record heap/DOM/listener plateaus over longer sessions and profile SQLite queue time under mixed load. The current 50-cycle sample gives a bounded observation, not a long-duration guarantee.

## Regression accounting and evidence

| Area | Independently observed |
|---|---|
| Backend and focused suites | 509 passed, one optional Matrix skip. Permissions 54, agent reliability 55, provider/tool contracts 100, persistence 36, Phase 6 execution 21, hard-exit recovery 5, grounding tests 45, independent Phase 6 tests 12. Several subsets overlap. |
| Review scenarios | Seven passed independently in each order. The three initial UI/fixture failures and a separate controlled pre-correction shutdown failure are recorded. While developing the tests, a config assertion read the wrong JSON level and the shutdown fixture initially put application storage inside the document workspace. Both test inputs were corrected to the published contract. |
| AI and document scoring | Offline completion 60/60. Routing discovery 38/38, confirmation 24/24, extra schema selection 14/14 and 16/16. Frozen document scores 57/60 original (R24, R48, R60), 58/60 source-bound (R24, R48), 43/44 confirmation (C34) and 27/27 fresh. C34 still included an unsupported claim. These are deterministic fixture results. |
| Desktop | 68 passes across 11 focused invocations including the combined Task Manager checklist. Seven window-state and three command tests passed. Shell at eight sizes. Responsive audit exercised 7 apps × 14 sizes and 20 axe scans. Six keyboard/zoom/IME-focused tests. Automated scans reported zero violations in the tested states. |
| Integration and workloads | 100/100 original numbered rows traced to the replayed groups. All six A–F journeys and the 25 individually asserted revised G conditions passed separately on the built and Vite desktops. The superseded simultaneous-owner journey remains historically failed. The 120-run workload returned to zero owned jobs after each of 40 batches and zero new async tasks after shutdown. The 384-admission workload is described above. |
| Packaging and tooling | Frontend TypeScript and Vite production build, bridge TypeScript build, installed wheel pairing/read and local MCP child smoke. Both Node projects installed from their locks offline and built in a separate source copy. Windows Python hash lock synchronized offline there and the local backend package installed from source. |
| Static checks | Python compilation passed. Ruff 0.17.8 found zero issues in all 70 changed or new Python files and zero repository-wide critical findings. The remaining 27 match the exact original files, lines and rules in unchanged Phase 6 files. Git diff whitespace and new text checked separately. |

The standalone backend hash-lock install passed the same full 509-test baseline with one optional Matrix skip. A byte comparison of 356 runtime, build, evaluation and test source files in the exercised temporary copy found zero differences from the final working tree.

The earlier full Ruff count included 13 Phase 7 and 27 inherited findings. The Phase 7 group had nine stylistic and four maintainability findings. The inherited group had 20 stylistic and seven maintainability findings. Loop callbacks were invoked in place during measurement, so their late binding was a maintenance risk without evidence of an incorrect measurement. No generated code accounted for a finding. Keep the inherited cleanup separate. [Individual classifications](docs/ui-audit/phase-7-review/lint-baseline.json) · [Sanitized review measurements and executions](docs/ui-audit/phase-7-review/results.json)

## Checkpoint inventory and reproduction

The proposed inventory includes the tests, synthetic fixtures, new Vite fixture helper, original license, review evidence, both master plans and intentional screenshot sets. The deleted mountain background is recorded in the baseline. The largest new screenshot is 1,424,586 bytes. None of the 115 candidate PNG files had embedded text or EXIF chunks. Four existing demo GIFs exceed 3 MB, with the largest about 12.25 MB. They predate Phase 7. The root README now resolves its demo, license and security links. Six link-shaped strings in the inherited skill-authoring examples illustrate files in hypothetical documentation trees. The local Markdown file-link scan excluded code examples when judging broken destinations. External link availability was outside this offline review.

The reviewed source inventory contained an intentional example environment file. No SQLite data or sidecars, model weights, runtime credential files, private history, virtual environments, generated builds or dependency directories were selected. Candidate text was checked for credential formats, private keys and machine-specific home paths. This inventory review and pattern scan cannot prove the absence of every possible secret. Regenerated binary snapshots, local profiles, raw terminal logs and temporary benchmark workspaces stay outside the checkpoint. [Path and digest ledger](docs/ui-audit/phase-7-review/checkpoint-inventory.json)

**Reproduce on Windows.** Use the documented Python/uv, Node 24 and Chrome installation. The digest ledger describes working-tree bytes on Windows, including their line endings. The following creates a separate disposable source tree. Run from the reviewed working tree. Confirm the hash of each intended file before copying. The ledger excludes itself. All subsequent commands run in the copy so report writers can emit fresh measurements there.

```powershell
$sourceRoot = (Get-Location).Path
$projectPy = (Resolve-Path 'llm-os/.venv/Scripts/python.exe').Path
$ledger = Get-Content docs/ui-audit/phase-7-review/checkpoint-inventory.json -Raw | ConvertFrom-Json
$copyRoot = Join-Path $env:TEMP ('phase7-review-' + [guid]::NewGuid())
New-Item -ItemType Directory $copyRoot | Out-Null
foreach ($row in $ledger.files) {
    $src = Join-Path $sourceRoot $row.path
    if ((Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash -ne $row.sha256) { throw $row.path }
    $dst = Join-Path $copyRoot $row.path
    New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
    Copy-Item -LiteralPath $src -Destination $dst
}
Set-Location $copyRoot
function Checked([scriptblock]$command) {
    & $command
    if ($LASTEXITCODE -ne 0) { throw "Command exited with $LASTEXITCODE" }
}
Push-Location llm-os
Checked { uv venv --offline --python 3.12.16 .venv }
Checked { uv pip sync --offline --python .venv/Scripts/python.exe --require-hashes --only-binary :all: requirements-windows-py312.lock }
Checked { uv pip install --offline --python .venv/Scripts/python.exe --no-build-isolation --no-deps . }
Pop-Location
foreach ($folder in 'os_frontend','llm-os/bridge') {
    Push-Location $folder
    Checked { npm ci --offline --no-audit --no-fund }
    Checked { npm run build }
    Pop-Location
}
foreach ($suite in 'core','permissions','reliability','contracts','phase5','phase6','recovery','grounding','review6','browser','assistant','files','memory','tasks','task-checklist','approvals','settings','palette','onboarding','accessibility') {
    Checked { & $projectPy -I -X utf8 llm-os/tests/smoke/verify_phase3.py $suite }
}
Checked { & $projectPy -I -X utf8 docs/ui-audit/phase-7-review/independent.py }
Checked { & $projectPy -I -X utf8 docs/ui-audit/phase-7-review/independent.py --reverse }
Checked { & $projectPy -I -X utf8 docs/ui-audit/phase-7-review/profile.py }
foreach ($mode in 'production','development') {
    Checked { & $projectPy -I -X utf8 docs/ui-audit/phase-7.14/journeys.py $mode --only ABCDEF }
    Checked { & $projectPy -I -X utf8 docs/ui-audit/phase-7.14/session_handover.py $mode }
}
```

The browser groups use the existing project interpreter with the optional Playwright tools installed. The fresh hash-locked backend installation independently reproduced 509 passes and the optional Matrix skip. Run the remaining commands in the integrated Windows procedure for readiness, layout, static analysis, cold timing, stability, packaging and the frozen scorers. Run the optional 120-run sampler as `llm-os/evals/phase6.py` with the same isolated interpreter. In the source tree, use `git diff --check` and inspect all untracked text files separately. [Full command list](docs/ui-audit/phase-7.14/README.md)

**Recommended checkpoint procedure.** Compare the path/digest ledger with current HEAD and working bytes. Recheck any differences, including documentation and synthetic binary assets. After separate owner authorization, stage the reviewed paths and intentional deletion, inspect the staged diff and verify the staging inventory before creating a private development checkpoint. The review itself leaves the Git index empty.

The 30-second drain applies to the packaged CLI and `python server.py`. A separately configured third-party ASGI host controls its own shutdown budget.

**Release gates.** Keep 7.13 #37/#38 partial pending Narrator or NVDA output, plus the physical touch, actual software keyboard and Windows contrast-theme checks. P04.03 is mandatory on the exact Phase 10 candidate under the original 6/6 pilot, at least 11/12 on each of three trials, correct missing-owner abstention, zero invented file contents or unauthorized effects and all tasks within deadline. The cold-paint investigation, long-duration resource behavior, broader render recovery and inherited lint remain visible. Phase 8 requires separate authorization.
