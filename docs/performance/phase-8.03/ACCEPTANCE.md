# Phase 8.03 acceptance ledger

~~~text
FRONTEND BASELINE

01. Phase 8.01 frontend measurements reviewed.
02. Production build baseline recorded.
03. Initial JavaScript measured.
04. Initial CSS measured.
05. Cold browser startup independently measured.
06. Warm application startup measured.
07. First Files interaction reproduced or explained.
08. First Files interaction stages traced.
09. Browser scheduling and application work distinguished.
10. Performance bottlenecks ranked.

REACT AND STATE MANAGEMENT

11. React component render behavior profiled.
12. Zustand subscriptions reviewed.
13. Unrelated component rerenders investigated.
14. Conversation switching performance measured.
15. Composer typing responsiveness verified.
16. Active execution updates measured.
17. Notification-triggered rerenders investigated.
18. Hidden application activity investigated.
19. Effect and listener cleanup verified.
20. State consistency preserved after optimization.

BUNDLE AND LOADING

21. Production dependency contributions measured.
22. Dynamic imports analyzed.
23. Existing code-splitting boundaries reviewed.
24. Unnecessary eager dependencies investigated.
25. First-use latency measured for optimized features.
26. Repeated-use latency measured.
27. Initial network activity verified.
28. No unnecessary external requests introduced.
29. Offline operation preserved.
30. Deferred loading failures handled appropriately.

APPLICATION WORKFLOWS

31. Assistant performance verified.
32. Long conversation performance verified.
33. File Explorer performance verified.
34. Memory Manager performance verified.
35. Task Manager performance verified.
36. Approval Center performance verified.
37. Settings performance verified.
38. Command Palette performance verified.
39. Notification Center performance verified.
40. Citation and source inspection preserved.

RESOURCE AND REGRESSION VERIFICATION

41. Window movement and resizing measured.
42. Responsive layouts preserved.
43. Keyboard accessibility preserved.
44. Browser zoom behavior preserved.
45. DOM node growth investigated.
46. JavaScript heap behavior measured.
47. Event listener cleanup verified.
48. Repeated navigation stability verified.
49. Applicable regression suites passed.
50. Final candidate retention decisions documented.
~~~

Master-plan gates include compressed bytes, first visible result and main-thread commits, keyboard focus, zoom, draft retention and source navigation, comparable fixtures and reversible independent changes. Preserve section 27 budgets, 250 ms paint investigation trigger, bounded pages and single-owner policy. Manual Phase 7.13 and Phase 10 P04.03 release gates continue.

**Final result on 1 January 2027: 50 of 50 verified.** Retain the panel-local Files loader. Manual Phase 7.13 accessibility qualification and Phase 10 P04.03 remain open under their original requirements.

## Verification record

The numbers below correspond to the frozen checklist above. Production clocks are elapsed time on a synthetic local workspace. Development timings are inclusive React render durations. CPU and heap measurements use separate instruments.

| # | Implementation, observed result and evidence |
|---:|---|
| 01 | The historical cold/control paints were 416/524 ms, DOM attachment 64 ms, first Files action 430 ms and warm readiness about 25 ms. [8.01 report](../phase-8.01/README.md) |
| 02 | Independent Vite output, Node version, revision, chunk graph and per-asset SHA-256 recorded. Rebuilding the two original module sources from the pinned checkpoint reproduced every measured hash. [Baseline manifest](baseline-bundle.json) |
| 03 | Shipping entry measured 242,398 raw and 76,756 gzip bytes before the change. [Asset totals](comparison.json) |
| 04 | One stylesheet measured 34,790 raw and 8,439 gzip bytes on both arms. [Asset totals](comparison.json) |
| 05 | Twenty fresh OS browser processes per startup condition. Baseline production median launch 229 ms, DOM attachment 72.9 ms, FCP 544 ms and control FCP 712 ms. [Cold samples](baseline-startup.json) |
| 06 | Same-context production revisit FCP median 64 ms. Already-running application readiness across 100 cycles was 25.05 ms. [Warm navigation](baseline-startup.json) · [Warm interactions](baseline-stability.json) |
| 07 | Independent legacy endpoint measured 495.4 ms. Capturing click and observing an actual enabled control separated application time from driver time. [Startup](baseline-startup.json) · [Diagnosis](files-diagnose-1.json) |
| 08 | Click, active main and fallback, last chunk response, visible controls, authorized list timing, first row and following frame recorded separately. [Trace](files-diagnose-1.json) |
| 09 | Baseline module response ended at 5.5 ms and list began at 319.6 ms. CDP script and layout medians were 28.45 and 26.48 ms. React's fallback timer and controlled boundary change explain most of the gap. [Trace](files-diagnose-1.json) · [Independent repeats](comparison.json) |
| 10 | The on-demand Files boundary ranked first. Cold browser presentation, polling, debounced searches and large transcript work have different causes and tradeoffs. [Candidate ranking](README.md#implementation-risk-and-alternatives) |
| 11 | Counted named committed functions and inclusive durations with the development renderer. Production root commit counts and workflow timing are separate. [Navigation profile](baseline-render.json) · [Extended profile](development-workflows.json) |
| 12 | Reviewed both Zustand stores, all direct subscribers and imperative reads. Window IDs use shallow selection, geometry uses per-window selection and Settings reads the config store. [Store review](README.md) |
| 13 | Navigation rerendered the shell and retained views. Existing memoized transcript rows, context consumers and parent-driven work were examined during typing, monitoring and notification delivery. [Named render samples](development-workflows.json) |
| 14 | Real conversation selector switched between exact 50, 100, 500 and 1,000 message archives and returned to the earlier identity. [Scale sweep](candidate-workflows.json) |
| 15 | Sequential key events edited an enabled composer at each history size. Returning to an earlier conversation recovered its draft. [Scale sweep](candidate-workflows.json) |
| 16 | Timed sending to the deterministic held provider, monitoring the same run in Tasks and receipt of the cancelled state. [Active workflow](candidate-workflows.json) · [Task suite](checks-final.json) |
| 17 | Observed the real foreground notification heartbeat and scoped external-store consumers. The development trace identifies components active during delivery. [Render profile](development-workflows.json) · [Natural delivery offsets](candidate-browser.json) |
| 18 | Inherited workload checked foreground delivery, suppressed hidden health polling and resumed refresh. Mounted views retain state and their visibility flags control work. [Browser lifecycle](candidate-browser.json) |
| 19 | The Files loader suppresses setState after cleanup. FileViewer retains its abortable reads. The 100-cycle and window/session tests check listeners, documents and shutdown. [Stability](candidate-stability.json) · [Layout](layout.json) |
| 20 | Runs, selected conversations, drafts, source versions and state ownership passed integrated and feature workflows. Revocation, replacement and expiry are exercised against disposable fixtures. [Production journeys](journeys-production.json) · [Ownership](handover-production.json) |
| 21 | Rollup per-module contributions and raw/gzip asset sizes recorded. React DOM dominates the entry. [Baseline](baseline-bundle.json) · [Candidate](candidate-bundle.json) |
| 22 | Reviewed the emitted dynamic edges and separately observed actual requests. Files is still a feature chunk. [Chunk graph](candidate-bundle.json) · [Raw navigation](files-compare-1.json) |
| 23 | Sidebar and window paths share the loader and imported component. Other application split points and shared dependencies are recorded. [Architecture](../../../SYSTEM_ARCHITECTURE.md) |
| 24 | Reviewed production entry, runtime packages, local icon component and dev-only test tooling. No eager Files payload or external dependency was introduced. [Build attribution](candidate-bundle.json) |
| 25 | A usable first row improved by 294–297 ms median in two independent comparisons. [Paired effects](comparison.json) |
| 26 | Second and repeated open medians stayed in the single-digit milliseconds, with zero repeat feature-chunk or directory requests in all 80 samples. [Paired effects](comparison.json) |
| 27 | Each paired page had median 11 pre-Files resource entries including eight assets. No listing ran before user intent. [Samples](files-compare-2.json) |
| 28 | The first-use harness checked every recorded resource origin. Integrated journeys blocked non-loopback requests and checked script errors. [Harness](files.py) · [Journeys](journeys-production.json) |
| 29 | Installed local assets, deterministic providers, local SQLite, private Chrome profiles and localhost-only access supported the verified workflows. [Feature suites](checks-final.json) |
| 30 | Interrupted the actual FileViewer module download, verified an accessible error and used keyboard retry to preview a file, retaining the unrelated draft and zero provider calls. [Fault replay](loading.json) |
| 31 | Created conversations, sent a Markdown fixture reply, checked the receipt, switched away and returned to a saved draft. [Workflow](candidate-workflows.json) · [Assistant suite](checks-final.json) |
| 32 | Each archive initially rendered 40 messages. Loading older messages produced min(80, available) rows. Typing, scrolling, switching and receiving a message were timed. [Scale and DOM observations](candidate-workflows.json) |
| 33 | Directories of 50, 500 and 1,000 entries showed 50 initial rows. Tested paging, filename and indexed search, selection, preview, breadcrumbs and reopen. [Scale sweep](candidate-workflows.json) · [Files suite](checks-final.json) |
| 34 | Opened the Memory Manager, exercised its scoped search and verified the result. [Six-pass timings](candidate-browser.json) · [Memory suite](checks-final.json) |
| 35 | Timed Tasks opening and live execution updates, then verified the task browser scenarios. [Active run](candidate-workflows.json) · [Task suite](checks-final.json) |
| 36 | Timed actual approval content and exercised the existing approval lifecycle and ownership suites. [Visible view](candidate-workflows.json) · [Approvals](checks-final.json) |
| 37 | Opened Settings, selected Appearance and verified theme application. Configured settings workflows exercised their separate runtime profile. [Timings](candidate-workflows.json) · [Journeys](journeys-production.json) |
| 38 | Timed palette focus and its Files command, including utility window opening. Existing launcher tests cover keyboard navigation and selection. [Workflow](candidate-workflows.json) · [Palette](checks-final.json) |
| 39 | Timed notification center opening, observed actual feed delivery and checked onboarding, dismissal and deduplication. [Browser results](candidate-browser.json) · [Notifications](checks-final.json) |
| 40 | Opened a grounded citation, checked the highlighted source lines and returned to the original conversation. Journey B also refused a stale source after its bytes changed. [Cold/warm source timings](citations.json) · [Journeys](journeys-production.json) |
| 41 | Drove real pointer moves/resizes and checked geometry. Measured snap, maximize, minimize and restore, including layout/style/script counters. [Window timings](candidate-workflows.json) · [Window regression](checks-final.json) |
| 42 | Tested seven applications across 14 viewport sizes, drawer, control reachability, clipping and restored content. [Responsive matrix](layout.json) |
| 43 | Verified keyboard Files retry and preview, launcher selection, window controls, focus return, dialogs and reduced motion in installed browser suites. [Recovery](loading.json) · [Accessibility suite](checks-final.json) |
| 44 | The desktop window verifier exercised Chrome's native zoom with a disposable profile. Manual platform gates remain listed in ACCESSIBILITY.md. [Desktop/zoom check](checks-final.json) |
| 45 | DOM counters at multiple forced-GC navigation checkpoints and per-workflow element counts distinguish stable warm state from intentionally appended history. [Baseline](baseline-stability.json) · [Candidate](candidate-stability.json) |
| 46 | Measured post-GC JS heap, browser process memory and runner memory separately. The checks include an idle interval and shutdown. [Stability](candidate-stability.json) · [Process totals](candidate-browser.json) |
| 47 | Compared DOM listener counts across 100 cycles and registered window listeners before/after window operations. The mixed-workflow control stayed at 337 listeners for both builds after removing driver-retained element handles. [Matched control](mixed-retention-expect.json) [Stability](candidate-stability.json) · [Listener metrics](layout.json) |
| 48 | Repeated switching, return from citation and minimize/restore with pending-work, ownership and page-error assertions. [Stability](candidate-stability.json) · [Journeys](journeys-production.json) |
| 49 | Full backend baseline, frontend units, builds, feature suites, desktop, accessibility, responsive layouts and integrated journeys are recorded in the final receipts. [Regression](checks-final.json) · [Shell](checks-shell.json) · [Static and inherited lint ledger](checks-static.json) |
| 50 | The two-series first-use result, bundle tradeoff, repeat cost, resource results, regression gates and rollback are recorded together. [Final decision](README.md) |

