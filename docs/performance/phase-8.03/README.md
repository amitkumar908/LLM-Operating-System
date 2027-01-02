# Phase 8.03 frontend performance

**Retained, 1 January 2027. All 50 Phase 8.03 items are verified.** The on-demand Files panel made the first usable file row approximately 294–297 ms faster across two alternating 20-pair series. First citation inspection also improved by 275 ms. The entry grew by 136 gzip bytes. Repeat navigation, memory, ownership and the full offline regression suite passed. The preloading, selector, virtualization and gesture alternatives were screened out before implementation. The Phase 8.02 SDK candidate remains rejected. Phase 8.04 is ready for separate authorization. [Numbered ledger](ACCEPTANCE.md) · [Matched effects](comparison.json)

## What the desktop does

Frontend performance is the time and resources it takes to finish an action a person can see and use. For Files that means clicking a file row, which requires both the controls and the directory response. A fast HTTP response alone cannot answer that question.

React receives an event, schedules state updates and calls components to describe the next screen. It compares that description with the prior tree (reconciliation), commits changed DOM, then runs effects such as FileViewer's directory fetch. Chrome calculates styles and layout, paints pixels and composites a frame. An animation-frame callback gives a presentation opportunity. It cannot measure physical display latency.

The shell owns the active application, visited routes and conversations. Its children can render again when a parent or context value changes. Zustand's window and configuration stores notify subscribing components. A window selects its record, the taskbar selects ids with shallow equality and each button selects its own title and active status. The Settings form consumes its complete config store. An update producing a new object reference can wake a subscriber even if the properties it displays are equal.

Vite builds an entry script and shared and feature chunks. Loading and evaluating more code at entry can delay pairing. Deferring all feature work can delay a first click. Repeated navigation benefits from the browser module cache and the shell's retained panels. Phase 8.02 demonstrated this tradeoff on the server. Deferring the SDK moved work to first provider use and was reverted. Optional interactive terminal imports for one-shot CLI commands remain a future experiment.

## Pre-change investigation and decision rule

Eight fresh sessions, 50 synthetic file rows each, placed the median sidebar state commit at 2.35 ms, fallback at 2.4 ms, module transfer complete at 5.5 ms, controls at 318.25 ms, list start at 319.6 ms, response end at 336.85 ms and usable row at 372.9 ms. The historical driver-style control endpoint measured 454.9 ms. These wall clocks include different events. CDP counted 28.45 ms of script and 26.48 ms of layout across the instrumented action. The installed React DOM implementation sets FALLBACK_THROTTLE_MS to 300. The idle gap after transfer and before the mount effect identifies a testable scheduling explanation. [Diagnostic trace](files-diagnose-1.json)

Test a local on-demand loader only for FileViewer. It should commit the explorer upon module resolution without mounting a shared fallback or moving document access earlier. Keep one shared feature chunk. Retain only for a material first usable row improvement in both paired series, preserved warm behavior, acceptable initial bytes/startup and passing data, focus, lifecycle and resource checks. The matching test must see zero pre-open Files API requests and retained, visible controls and a usable synthetic row. The existing 250 ms paint trigger still applies. Avoid adding global memoization, speculative document fetches or virtualization without evidence.


## Startup and presentation

| Median, 20 per condition | Original 8.01 | Reproduced baseline | Candidate |
|---|---:|---:|---:|
| Fresh production FCP | 416 ms | 544 ms | 538 ms |
| Fresh plain HTML FCP | 524 ms | 712 ms | 682 ms |
| Fresh production DOM attachment | 64 ms | 72.9 ms | 72.2 ms |
| Fresh Chrome launch for production | — | 229.3 ms | 219.1 ms |
| Pairing control visible, cold | — | 129.5 ms | 127.6 ms |
| Pairing control visible, same-context revisit | — | 47.9 ms | 47.7 ms |
| First Files action, cold driver clock | 430 ms | 495.4 ms | 199.9 ms |
| First Files action after warm page reload | — | 343.9 ms | 62.9 ms |

FCP p95 was 628 → 560 ms cold and 80 → 84 ms on the warm page revisit. The plain control exceeded 250 ms and took longer than the application cold in both runs. The threshold remains an investigation trigger. The paired Files sessions independently showed inconsistent FCP direction. One filtered startup trace per build recorded EvaluateScript 0.78 → 0.84 ms, Layout 18.28 → 16.43 ms and Paint 0.39 → 0.38 ms. These named events do not cover every module or measure desktop compositor presentation. A fresh page in a warm browser still has a new React tree. Revisiting an already-mounted Files panel is a different workload. [Baseline](baseline-startup.json) · [Candidate](candidate-startup.json) · [Filtered baseline timeline](baseline-startup-trace.json) · [Filtered candidate timeline](candidate-startup-trace.json)

## Two independent comparisons

Windows 11, Chrome stable, a fresh browser process and empty browser context per arm per pair, warm OS caches uncontrolled, loopback origin, 50 synthetic UTF-8 files. Within each pair the arm that ran first alternated. Series two reversed the starting order. Each browser ran one first open and two returns through Assistant. All 80 observations are included. Instrumentation used a capturing click listener, a MutationObserver, enabled controls with layout boxes, resource timing, CDP cumulative counters and an animation-frame check. Playwright's dispatch and wait time appears in its own columns. Script, task and layout counters overlap and cannot be summed. Browser counters cannot separate React rendering from every other function. The development fiber measurements below answer that question separately.

| Endpoint in ms | Series 1 baseline → candidate, median (p95) | Series 2 baseline → candidate, median (p95) |
|---|---|---|
| First visible search control | 316.6 → 19.6 (325.3 → 23.2) | 317.8 → 21.9 (328.5 → 24.7) |
| First usable row | 367.7 → 71.2 (379.0 → 84.2) | 369.5 → 75.6 (389.4 → 88.2) |
| Frame following row | 370.3 → 74.5 (383.4 → 88.3) | 372.2 → 79.8 (394.2 → 93.3) |
| Driver to visible controls | 451.3 → 173.6 (486.9 → 199.4) | 465.7 → 173.5 (494.7 → 225.3) |
| Second usable row | 5.9 → 5.9 (8.4 → 8.2) | 7.5 → 6.2 (10.2 → 9.2) |
| Third usable row | 6.8 → 6.9 (9.5 → 10.0) | 7.8 → 8.3 (9.5 → 10.0) |

The first-row median differences were −296.55 and −293.85 ms, or −80.65% and −79.54%. Resampling the 20 pairs within each series gave 95% percentile intervals for the median paired difference of [−300.55, −291.65] and [−298.30, −288.70] ms. These intervals describe this laptop and fixture. The paired FCP medians were 556 → 540 and 584 → 590 ms. Its direction varied. CDP first-open task time fell from 83.9 to 70.9 and 84.1 to 74.8 ms. Script and layout stayed around 25 ms apiece. Most of the 294–297 ms saving came from scheduling the commit earlier. The 430 ms historical action includes automation polling and actionability checks. Physical frame presentation and exclusive module evaluation were not directly measured. [Raw series 1](files-compare-1.json) · [Raw series 2](files-compare-2.json) · [All minima, maxima, p95 and paired effects](comparison.json)

A separate 20-pair source inspection test opened Files for the first time from an actual grounded citation. It timed the click on Open document through visible, highlighted source text and two frames. Median (p95) fell from 443.3 (455.2) to 168.2 (187.3) ms. Reopening that citation took 169.2 (187.0) and 165.7 (186.5) ms. The same fresh contexts measured the first focused command palette at 420.3 / 424.0 ms and its repeat at 59.9 / 59.5 ms baseline/candidate. This isolates the launcher's own first-use cost from the time spent opening a Files window through it. [Source and palette samples](citations.json)

## Bundle and network

| Production asset | Baseline | Candidate | Change |
|---|---:|---:|---:|
| Entry JS, raw | 242,398 B | 242,816 B | +418 B |
| Entry JS, gzip | 76,756 B | 76,892 B | +136 B |
| CSS, raw / gzip | 34,790 / 8,439 B | 34,790 / 8,439 B | 0 B |
| All JS, raw / gzip | 375,731 / 126,031 B | 375,966 / 126,121 B | +235 / +90 B |
| Emitted JS / CSS files | 16 / 1 | 16 / 1 | 0 |
| Paired page resource entries before Files, median | 11 | 11 | 0 |

Compression in this table uses the same Python gzip settings as the original 76,756-byte baseline. Node gzip values in the build manifests use a different zlib implementation. Rollup credits React DOM with 561,283 rendered pre-minification units in the entry, React with 20,311, scheduler with 11,468 and Zustand with 1,608. These contributions cannot be equated with independently compressed transfer sizes. The build manifests enumerate each emitted module, shared import and dynamic edge. React DOM appears in one chunk. Shared utility imports are references to emitted chunks. Vite and axe remain development dependencies. The application uses its own Icon component, a single stylesheet and local resources. There is no separate eager icon library, CDN font request, duplicated CSS payload or new production dependency. First Files opened exactly one listing in each of 80 sessions. Returning to the same panel issued zero new listings or chunk requests.

All 41 TypeScript source filenames are distinct and appear in the candidate module graph. The four source stylesheets emit one CSS asset. The largest deferred bundles are Terminal (31,749 raw bytes) and FileViewer (17,028 raw bytes). At the opposite extreme, a 66-byte CommonJS interop chunk re-exports an entry binding to four consumers. The measured first sidebar open fetched only one JS chunk after pairing. Manually merging all small chunks would change the loading costs of other routes and has no demonstrated first-row benefit here. The build confirms production React modules and emitted code after tree shaking. It cannot establish that every retained function or icon path is exercised. [Candidate module graph](candidate-bundle.json)

## Implementation, risk and alternatives

| Priority | Hypothesis | Benefit and cost | Decision |
|---|---|---|---|
| 1 | Resolve FileViewer in the visible panel | About 300 ms on a high-value first action. One small wrapper and one module reference per JS realm. Navigation, list requests and access checks continue to use existing owners. | Tested separately in two crossover series. |
| 2 | Preload Files or import it at startup | The transferred chunk finished in 5.5 ms. Early loading adds entry or idle work for users who never visit Files. | Screened out before implementation. |
| 3 | Split the Settings store subscriber or memoize the shell | Adds selector or prop contracts and a stale-state risk. One config subscriber, selective window subscriptions and bounded transcript pages already exist. | No separate implementation without evidence of a costly unrelated subscription. |
| 4 | Virtualize history and file rows | Could reduce DOM after many explicit page loads. Adds keyboard, browser-search, text-selection and scroll-anchor complexity. | Keep paging and test the full supported size sweep. |
| 5 | Throttle window movement | Could save layout during dense pointer input. Deferring updates may harm keyboard geometry and final persisted size. | Measure gestures and verify focus and geometry first. |

The wrapper holds the imported component type. It never caches a path, response, conversation, token or document. Both sidebar and utility windows use the same implementation. Mounting it starts an import. Only FileViewer's existing effect can start a listing. Unmounting during import suppresses the pending state update. After a failed fetch the Files panel offers a keyboard-operable retry, while the rest of the desktop and its draft remain available. The local failure injection verifies subsequent preview and zero provider calls. Existing views continue to control their own loading boundaries. [Implementation](../../../os_frontend/src/components/FilesOnDemand.tsx) · [Fault and retry evidence](loading.json)

## Resource retention

| Production metric | Baseline | Candidate |
|---|---:|---:|
| Warm Files readiness, 100 cycles, median / p95 | 25.05 / 26.30 ms | 25.42 / 26.39 ms |
| Select through two frames, median / p95 | 22.35 / 23.70 ms | 22.80 / 23.80 ms |
| Post-GC heap after 100 cycles | 5,183,772 B | 5,192,116 B |
| Documents / nodes / listeners at cycle 100 | 1 / 532 / 248 | 1 / 532 / 248 |
| Renderer task time over 60 s idle | 0.025 s | 0.026 s |
| Runner CPU over 60 s idle | 0.188 s | 0.156 s |
| Active jobs / transactions at cycle 100 | 0 / 0 | 0 / 0 |

Post-GC heap rose across checkpoints on both builds, by 0.85 / 0.88 MB from cycles 1 to 100. The matched end difference was 8,344 bytes (0.16%). The data supports comparable retention over 100 cycles. It cannot establish a permanent memory plateau. The idle workload starts recording immediately after returning to Assistant. Both builds made four health reads. One conversation-history read also fell inside the candidate recording window, consistent with the existing foreground history refresh. Neither recording included a Files request in that interval. After the document/memory/notice exercises both ended at 790 nodes and 273 listeners. Closing the host released the history lease and left zero pending operations and jobs. The separate responsive audit measured 22 registered window listeners before and after opening and closing windows. [Baseline lifecycle](baseline-stability.json) · [Candidate lifecycle](candidate-stability.json) · [Layout and listeners](layout.json)

The six-pass mixed browser census ended at 2,626 / 4,448 listeners before forced GC, and aggregate browser private bytes of 370 / 383 MB. This warranted a matched-screen investigation. During nine cycles of the same mixed workflows, both builds displayed exactly 757 attached elements, while the original Playwright visibility waits retained detached task, window and explorer trees. Both ended at 10,188 counted nodes and 1,059 listeners after GC. Heap paths led to V8 global handles. In the installed Python Playwright version, Locator.wait_for calls the frame API that returns an ElementHandle. Switching only the six per-cycle readiness waits to equivalent visibility assertions eliminated the linear growth. Both builds then had **1,461 nodes and 337 listeners at every measured checkpoint** (cycles 1, 3, 6 and 9). The candidate's final heap was 5.88 MB versus 5.87 MB on the baseline. No production listener change was justified. Raw heap snapshots were analyzed in memory. The receipts contain counts, element types and sanitized reference chains. [Original waits](mixed-retention.json) · [Visibility-assertion control](mixed-retention-expect.json)

## Scale, interactions and state ownership

These exploratory production observations include the driver action, a visible result and two animation frames. Each size was measured once per arm. They verify bounded behavior and identify where to profile next. Only the paired Files experiment supports a causal speedup claim.

| History size | Open, baseline / candidate ms | Older page, baseline / candidate ms | Type 12 characters, baseline / candidate ms |
|---:|---:|---:|---:|
| 50 | 168 / 164 | 157 / 153 | 80 / 62 |
| 100 | 140 / 156 | 176 / 157 | 69 / 64 |
| 500 | 142 / 142 | 158 / 158 | 68 / 66 |
| 1,000 | 141 / 141 | 158 / 158 | 65 / 67 |

Each history opened on its latest 40 visible messages. The older-page action prepended up to 40 more and recorded scroll geometry. Returning to the 500-message conversation took 141 ms on the candidate and restored its draft. A completed Markdown response took 174 ms. A held deterministic run became visibly active in 143 ms, opened in Tasks in 191 ms, and reached its cancelled state in 156 ms. These times include API, driver and rendering. The 1,000-message typing sample had 4.64 ms of script, 2.01 ms of layout and zero API requests. The 1,000-message test did not mount 1,000 rows or repeatedly paginate to exhaustion. [Baseline actions](baseline-workflows.json) · [Candidate actions and request timings](candidate-workflows.json)

| Directory size | Visible first page, baseline / candidate ms | Candidate list response / TTFB ms | Candidate script / layout ms |
|---:|---:|---:|---:|
| 50 | 909 / 156 | 44.7 / 43.9 | 6.4 / 3.4 |
| 500 | 175 / 175 | 66.3 / 65.5 | 11.6 / 5.2 |
| 1,000 | 293 / 292 | 152.3 / 151.4 | 11.2 / 4.2 |

The 50-file action followed the first inline Files selection and includes waiting for that view to appear. Later actions start in the mounted explorer. All three returned 50 initial entries. On the 1,000-file fixture, the next page took 257 ms, filename search 406 ms, preview 141 ms, returning via breadcrumb 90 ms, and reopening the folder 257 ms. The next-page response itself was 137 ms. The preview separately read metadata and file contents at approximately 5 ms each. Indexed search took 396 ms including its debounce. TTFB includes the server and loopback stack. Isolated backend execution time cannot be inferred by subtracting it from the browser action.

The cold compound palette-to-Files window action took 1,258 / 1,291 ms baseline/candidate. The next open took 109 / 123 ms. That flow opens the launcher, enters a query, activates the desktop and waits for the window's root directory. Its first-use cost remains worth tracing separately. Restoring the candidate's minimized Files window took 75 and 60 ms. The 8-step pointer move took 174 ms including automation, with 0.97 ms of layout. Resizing took 174 ms and 3.55 ms of layout. Each incurred eight layouts and zero observed long tasks. Switching themes took 44 and 43 ms. Opening the narrow drawer took 72 ms including the frame wait. Native window geometry, keyboard, snap and zoom assertions ran independently. [Per-action counters](candidate-workflows.json) · [Viewport metrics](layout.json)

| Development interaction | Named rendered components and inclusive time |
|---|---|
| 20 navigation changes on the original shell | AppShell rendered 20 times at median 13.8 ms. FileViewer rendered 21 times at 2.1 ms. The parent's duration includes descendants. |
| Open the 1,000-message archive | 40 TranscriptMessage renders, median 0.45 ms, and 20 MessageBody renders, median 0.1 ms. |
| Type 12 characters after loading older rows | 12 SavedRuns renders, median 4.65 ms. No TranscriptMessage or MessageBody renders were observed. The existing memoized rows already protect the expensive subtree. |
| Open evidence, monitor a run, open Approvals | EvidencePanel rendered once at 2.0 ms. TaskManager rendered four times at median 1.4 ms when opening the monitor. Actions rendered twice at median 5.95 ms. |
| Open Memory and Settings | MemoryManager mounted at 5.7 ms. Settings rendered twice at median 2.4 ms. Visiting a route also rerendered mounted hidden views such as FileViewer. |
| Natural foreground notification delivery | NotificationButton rendered once at 0.4 ms. SavedRuns also rendered twice during the observation window. No AppShell render was observed. Temporal overlap cannot establish that a notice caused the transcript work. |
| Window movement | Window rendered eight times at median 1.2 ms. The closed ApplicationLauncher subscribes to the window map and rendered eight times at 0.2 ms. FileViewer had no observed render during movement. |

The shell's conversation library, selected run and per-conversation drafts have different lifetimes from the Zustand window/config stores. Config edits, pending reads and revisions are cleared on session expiry. NotificationButton subscribes to its stable external store snapshot. Window geometry updates can replace the windows map even with the same keys. WindowManager and Taskbar use shallow ID selection, while the launcher consumes the map. A conditional launcher subscription is a possible follow-up if denser gesture traces show a frame problem. The measured hidden work and config edit paths did not justify a separate selector or caching change. History refresh reads the current server state, citations check versions and FileViewer continues to abort superseded reads. [Named component profiles](development-workflows.json) · [Original profile](baseline-render.json)


## Remaining bottlenecks

1. The cold palette-to-Files window was the slowest observed direct desktop command at about 1.3 s. Profile launcher, command activation, DesktopTools and window readiness separately before attempting another route change.
2. Notification delivery took a median 10.48 / 9.99 s baseline/candidate across six offsets, and at worst 16.00 / 15.02 s. The foreground heartbeat determines delivery time. Opening the actual candidate notification center took 438 ms on its first measured use and 71 ms on its second. Both builds made zero health requests during the 16.5-second controlled hidden interval. Changing the heartbeat would trade latency for wakeups and backend traffic.
3. Cold production FCP remains above the 250 ms investigation trigger. A fresh plain page was slower than the desktop on this host. More work is needed to distinguish OS/browser presentation from application startup before changing the entry.
4. Content-bearing Memory and Approvals views took 374 and 375 ms on their first candidate visit, then 72 and 73 ms. Settings took 140 and 74 ms. These are exploratory driver timings. The 1,000-file listing is a separate server-response cost behind a bounded 50-row page.

The inherited six-pass driver measured Files root commits of 1 then 2 on the original first/return path, versus 4 then 2 on the candidate. That sampler stops at the accessible main region and two frames, so the earlier baseline endpoint can precede the content commit. The matched first-row experiment measures both arms to a completed useful result. The preview and repeated resize workflows produced the same commit counts on later passes. [Original mixed workflows](baseline-browser.json) · [Candidate mixed workflows](candidate-browser.json) · [Usable-control sweeps](candidate-workflows.json)

## Interview notes

| Question | Answer in this desktop |
|---|---|
| What happens between a click and a painted row? | The event handler updates state, React renders a description of the next UI (the virtual DOM), reconciles it with the previous tree and commits DOM changes. The Files mount effect requests a page. Receiving rows causes another render. Browser style, layout, paint and compositing follow. |
| Why can a component rerender when its own data didn't change? | A parent render, a replaced context value, a changed prop or a subscribed snapshot can schedule it. AppShell constructs a chat context value. Each dependent view may run during shell navigation. A rerender can produce identical DOM. |
| What is referential equality? | Two objects with identical fields can have different identities. The window manager uses shallow comparison for the array of IDs and separate subscriptions for active status and geometry. This limits fan-out during pointer moves. |
| How do memoization tools differ? | React.memo can reuse a component render when props compare equal. Window.Content compares component, props identity and configuration. FilePreview uses useMemo to split text into lines when its data changes and derive matching lines. AppShell uses useCallback to preserve the navigation handler across renders until its dependency changes. Dependency changes invalidate either cache, and context or local state can still update a memoized component. |
| How do lazy loading, splitting and tree shaking differ? | Splitting emits a separately fetchable chunk. Lazy loading decides when it is requested. Tree shaking removes demonstrably unused exports at build time. Here Files still has its own chunk, fetched on intent, while React DOM is needed by the entry. |
| What did the event loop contribute? | An interaction task can finish while a promise is pending, and React can schedule a later commit even after the promise resolves. The module transferred in milliseconds. Rendering the fallback preceded a roughly 300 ms gap before the baseline mount effect. |
| How does layout thrashing arise? | Repeatedly alternating style writes with synchronous geometry reads can force extra layouts. Window code updates stored geometry on pointer movement. The profiler counts actual layout work and checks the final bounds before changing gesture scheduling. A repaint can happen without new layout. |
| How do debouncing and throttling differ? | Filename search waits for typing to settle before sending the query. A throttle limits execution frequency across continuous input. Applying either to clicks, cancellation or final drag coordinates changes what a user experiences. |
| Why test pagination before virtualization? | Paging bounds the data request. Virtualization bounds the rendered subset even after more data arrives. A 1,000-message history initially requests 40 rows. Replacing this with virtual scrolling would add focus, selection, find-in-page and accessibility obligations. |
| How can a leak survive garbage collection? | A timer, event listener or retained DOM reference can keep an object reachable after its panel closes. GC reclaims unreachable data. Compare multiple post-GC checkpoints, listener counts, documents and pending jobs. A single heap snapshot cannot establish a leak. |
| Why separate tools? | The development renderer exposes named render counts and inclusive durations. Production resource timing, CDP and visible controls measure the shipping workflow. A stopwatch around a driver action includes tool and browser scheduling. |
| What is an example of improving a benchmark at users' expense? | Phase 8.02 accelerated startup by moving an import onto first provider activation and changing a failure mode. Here the decision uses first usable rows, repeat opens, startup, asset size, resource retention and restored drafts together. |


## Regression verification

| Verification on the retained implementation | Result |
|---|---|
| Backend suite | 513 passed, one existing optional Matrix skip |
| Frontend unit tests | 3 command tests and 7 window tests passed |
| Browser and protocol smoke tests | 62 passed. Assistant 6, Files 4, Memory 4, Tasks 6, Approvals 4, Settings 4, palette 5, notifications/onboarding 10, browser/protocol 13, accessibility 6 |
| Desktop and accessibility | Shell and window workflows passed, including native Chrome zoom, keyboard geometry and focus. Seven apps × 14 viewports passed 98 layout checks. Zero axe violations across 20 tested states. |
| Integrated journeys | A–G passed in production and development. The extended ownership suite passed all 25 checks in each build, including source-panel revocation. |
| Build and static checks | TypeScript and production frontend build passed, all 17 emitted JS/CSS hashes matched the measured build, bridge build passed, and critical/scoped Ruff and Git whitespace checks passed. Full Ruff matched all 27 inherited findings by file, rule and line. |
| Targeted regressions | Both paired series passed the visible-first-row comparison and the request-count assertions. Interrupted module fetch recovered through keyboard retry. Expiry during a paused import removed the shell and the eventual module response issued zero file reads. |

The backend runtime diff against the accepted checkpoint was empty. All feature checks used disposable data and deterministic providers. Static checks and the two independent performance series ran against the same retained asset hashes. [Main suites](checks-final.json) · [Static and hashes](checks-static.json) · [Shell](checks-shell.json) · [Responsive and axe](layout.json) · [Production ownership](handover-production.json) · [Development ownership](handover-development.json) · [Fault and expiry](loading.json)

## Windows reproduction and rollback

Use the repository root, the installed backend virtual environment, local Chrome and the frontend's Node 24.x toolchain. These commands use Playwright's existing Chrome channel and the installed npm dependencies. Run one browser workload at a time. The reports are written under this phase and the two static sites under the ignored .dist directory. To retain the published receipts, run in a disposable copy of the workspace.

```powershell
$phase = "docs/performance/phase-8.03"
$python = ".\llm-os\.venv\Scripts\python.exe"
node --version
node "$phase/build.mjs" baseline
node "$phase/build.mjs" candidate
& $python -I -X utf8 "$phase/files.py" diagnose
& $python -I -X utf8 "$phase/files.py" compare
& $python -I -X utf8 "$phase/citations.py"
& $python -I -X utf8 "$phase/summarize.py"
& $python -I -X utf8 "$phase/verify.py" final
& $python -I -X utf8 "$phase/loading.py"
& $python -I -X utf8 "$phase/retention.py"
& $python -I -X utf8 "$phase/retention.py" --assert-visible
& $python -I -X utf8 "$phase/replay.py" baseline startup stability browser
& $python -I -X utf8 "$phase/replay.py" candidate startup stability browser render
foreach ($arm in "baseline","candidate","development") {
    & $python -I -X utf8 "$phase/workflows.py" $arm
    if ($LASTEXITCODE) { throw "Workflow failed for $arm" }
}
foreach ($check in "shell","handover-production","handover-development","static") {
    & $python -I -X utf8 "$phase/verify.py" $check
    if ($LASTEXITCODE) { throw "Check failed for $check" }
}
```

If the default node is older, select the installed Node 24 binary before these commands. On this machine it was already available in the npm cache. This selects it only for the current PowerShell session.

```powershell
$node24 = Get-Item "$env:LOCALAPPDATA\npm-cache\_npx\fc23813621ce8aaa\node_modules\node\bin\node.exe"
$env:Path = $node24.DirectoryName + ";" + $env:Path
```

The build script reads the two original route modules from the accepted Git revision for the production baseline. The baseline and candidate snapshots coexist. The legacy startup sampler also serves a development comparator through live Vite. That comparator and the named development profiler always see the working frontend source. The published baseline development profile was collected before the source change. To reproduce that profile, use the original frontend source in a disposable checkout with these harnesses and run replay.py baseline render there. Running the candidate profile uses the retained source directly.

For a source rollback, restore the Files lazy import in AppShell.tsx and the FileViewer lazy import in Window.tsx as shown by the pinned revision, then remove FilesOnDemand.tsx after checking it has no callers. Rebuild the frontend and run the Files, window, accessibility and journey checks. This edit is independent of the Python runtime, database schema and stored conversations.

## Scope of the results

Windows build 26300, 16 logical CPUs, Chrome 159.0.8154.113 and Node 24.24.0. The original 8.01 Chrome patch was .112. The baseline and candidate in the controlled experiment used the same installed version. OS disk cache, Windows process scheduling, refresh timing and thermal state were uncontrolled. The preliminary diagnostic overlapped part of a separately running lifecycle workload. The two decision series ran sequentially after that workload stopped, used identical fixture sizes, and included slow observations. Individual scale and gesture samples are exploratory. Development instrumentation, synthetic providers and foreground loopback traffic limit extrapolation to other hardware and live inference.

Manual Narrator/NVDA speech, physical touch, software keyboard and native Windows contrast-theme checks remain open under Phase 7.13. P04.03 retains its original Phase 10 release thresholds. The next authorized performance investigation would be the planned Phase 8.04 API and execution workload. Begin with user-visible queue/cancellation timing under two conversations, preserving admission, ownership and execution limits. The one-shot CLI interactive terminal library is a separate future experiment. [Current environment](environment.json) · [Original release gates](../../../ACCESSIBILITY.md#final-manual-release-qualification)

