# Phase 7.13 accessibility and responsive qualification

The Windows production desktop passed the browser reflow, keyboard, input and semantic checks recorded below. Of the 60 original workflows, **58 passed and two have partial verification**. Items 37 and 38 have browser evidence for status and notification delivery. A person using Narrator or NVDA still needs to listen to the announcements. Physical touch, a real software keyboard and actual Windows contrast-theme appearance also remain open. Phase 7.14 awaits this review and separate authorization. P04.03 remains mandatory for Phase 10 at its original thresholds. [Original checklist and traceability](ACCEPTANCE.md) · [Human verification and engineering guide](../../../ACCESSIBILITY.md)

## Findings and corrections

| Impact | Observation before the correction | Implementation and observed outcome |
|---|---|---|
| High · input | Quick Chat treated composition Enter as a command. A response or readiness refresh could also disable a focused composer and leave focus on the page. | Quick Chat checks composition, legacy 229, modifiers and key repeats. Saved and temporary composers protect ordinary modified keys. Read-only in-flight fields retain focus, and submission still checks readiness and busy state. Large clipboard paste respected the native length limit. A fixture response completed with focus in the saved editor. |
| High · approval | Replacing the Preview form removed the focused control just as consequential decisions appeared. | Focus moves to the non-action heading on a new preview, its consequence is the accessible description, and Escape leaves it pending. Enter on the heading produced no file. Independently verified explicit rejection left existing content intact. |
| Moderate · responsive tools | At seven sizes, important File Explorer filters were beyond the right edge of the visible toolbar. The document itself reported zero horizontal overflow. | Wrapped the tools in the compact layout and made the file view vertically scrollable. A long Unicode filename, filters, sorting and per-file actions passed bounds and hit tests. |
| Moderate · memory and chat management | The memory editor could appear far from its trigger; deleting a record removed the active control. Rename/delete also replaced the conversation action. | New and existing memory editors focus their content. Save, cancel and removal return to Add memory. Rename focuses the title; delete starts on Back. |
| Moderate · Quick Chat placement | A saved floating position could fall outside a shorter or narrower viewport. The drag handle had no discrete placement control. | CSS constrains the panel to the current viewport. A native Move panel select enables keyboard and single-pointer placement. Closing restores the results toggle. |
| Moderate · contrast and semantics | Two newly opened dialog surfaces had text below 4.5:1 during the opacity animation. A nested conversation header exposed an extra banner. Several named generic containers needed an appropriate role. | Removed the dialog fade, replaced the nested header, added meaningful named regions/groups, and linked source and guide descriptions. The same automated scans returned zero violations. |
| Moderate · form errors and selected state | Rejected pairing codes and invalid settings lacked a field-level relationship to the explanation. Selected navigation depended mainly on color and weight. | Pairing exposes an invalid state for rejected codes; editing clears it. Settings exposes field ranges and related budget errors through stable per-instance IDs. Navigation adds a leading edge. |

The shell uses the existing header, rail, application surface and contextual pane. No new global resize subscription, network endpoint or authorization capability was required. axe-core is a development dependency loaded by the verifier. [Before File Explorer](before-files-320.png) · [After File Explorer](after-files-320.png) · [Before mobile drawer](before-drawer-390.png) · [After mobile drawer](after-drawer-390.png) · [Memory editor focus](after-memory-editor-focus.png)

## Responsive verification

Every row covers Assistant, Files, Memory, Tasks, Approvals, Settings and Desktop. At each size the harness sampled the active main region and page width. It then scrolled each rendered enabled button, input, textarea, select and summary in the main region into view and hit-tested its center for occlusion. Hidden surfaces and disabled controls were excluded from that probe. Separate tests exercised open dialogs, window controls, sticky composer, sources and navigation. The 98 combinations do not imply every possible data state on every device.

| Viewport in CSS pixels | Seven destinations | Result |
|---|---:|---|
| 320 × 568 | 7/7 | Passed |
| 360 × 800 | 7/7 | Passed |
| 390 × 844 | 7/7 | Passed |
| 412 × 915 | 7/7 | Passed |
| 768 × 1024 | 7/7 | Passed |
| 1024 × 768 | 7/7 | Passed |
| 1280 × 720 | 7/7 | Passed |
| 1366 × 768 | 7/7 | Passed |
| 1440 × 900 | 7/7 | Passed |
| 1536 × 864 | 7/7 | Passed |
| 1920 × 1080 | 7/7 | Passed |
| 2560 × 1440 | 7/7 | Passed |
| 844 × 390 landscape | 7/7 | Passed |
| 568 × 320 landscape | 7/7 | Passed |

## Evidence keys and regression results

The browser suites run the production JavaScript against actual loopback endpoints, temporary databases and deterministic local fixtures. The named suites below are executable through `verify_phase3.py`. Backend totals and their subsets overlap.

| Evidence key | Reproducible verification | Result |
|---|---|---|
| Grid, Tree, Axe, Contrast | Local verify.py, Chrome accessibility tree and axe-core 4.13.0. Pairing, seven apps in two themes, conversation manager, palette, guide, center and drawer. | 98 layout samples; 20 page/surface scans. The focused suite also scanned invalid pairing, invalid Settings, approval, cited file and both source themes. |
| Input, Approve, Source, Keyboard, Zoom | accessibility / phase713.py. Multilingual paste, IME and focus, preview, pairing error, source and settings, window/drawer focus, native zoom and text preferences. | 6 tests passed. |
| Shell, Windows | Existing phase-7.03.1 and phase-7.04 verify.py scripts with --workflows-only. | Both passed. Eight shell sizes, window bounds, keyboard arrangement, recovery and offline session edges. |
| Onboarding, Palette, Settings, Approvals | onboarding / phase712.py, palette / phase711.py, settings / phase710.py, approvals / phase709.py | 10, 5, 4 and 4 passed respectively. |
| Tasks, task-checklist, Memory, Files, Assistant | tasks / phase708.py, task-checklist, memory / phase707.py, files / phase706.py, assistant / phase705.py | 6, 6, 4, 4 and 6 passed respectively. |
| Browser | browser / phase2.py | 13 passed including protocol, pairing, restart and Vite proxy. |
| Server and persistence | core, permissions, phase5, phase6, recovery | 509 passed, one existing optional Matrix skip. Selected subsets passed 54, 36 and 21 tests. Five process crash/recovery checks passed. |
| Client and static checks | Production TypeScript and Vite build; test:windows; test:commands; scoped Ruff and backend critical rules; whitespace | Build passed; 7 window and 3 command tests passed. |

In a disposable Chrome profile the native zoom ladder gave 1262, 1010, 841, 721, 631 and 315 CSS pixels at 100, 125, 150, 175, 200 and 400 percent respectively. The device-pixel ratio independently confirmed each level. Notifications opened and returned focus at each level; all destinations were visited at 200 and 400 percent. A separate Chrome default-font preference doubled the root text size to 32px. The draft and notification actions worked at 320px. Forced-colors and reduced-motion media preferences were emulated in Chrome. The sampled focused header button measured 6.86:1 in light mode and 9.87:1 in dark mode.

## Measurements and self-review

The earlier Phase 7.12 bundle and the final Phase 7.13 production bundle ran on the same laptop, with fresh Chrome contexts, the same synthetic provider and the same 16-second idle interval. FCP is the paint of the initial pairing page. The post-pair heap sample followed forced garbage collection and preceded axe injection. The final entry was `index-B8-Aj8Ed.js` with `index-jCKEtxo8.css`. [Baseline measurements](before.json) · [Final measurements, AX trees and hit tests](after.json)

| Measurement | Phase 7.12 baseline | Phase 7.13 final |
|---|---:|---:|
| Initial JavaScript | 241,104 B | 241,462 B (+358 B) |
| Initial CSS | 34,549 B | 34,790 B (+241 B) |
| First contentful paint | 460 ms | 400 ms |
| Idle JS heap after GC | 3,266,764 B | 3,273,436 B (+6,672 B) |
| Idle renderer task time / 16 s | 3.01 ms | 2.73 ms |
| Idle network requests / 16 s | 1 | 1 |
| 28 resizes, wall time | 474.5 ms | 475.4 ms |
| Layout count / cumulative layout time | 56 / 13.99 ms | 56 / 14.29 ms |
| Window listeners before → after resizes | 22 → 22 | 22 → 22 |

These are single-run timing samples. The size deltas are exact. The idle request belongs to the existing paired workspace readiness cycle. The final pass recorded 834 control-center hits without a miss, zero horizontal page overflow and zero page errors or ResizeObserver loop warnings. In the notification regression, total JS listeners were 489 after both 10 and 20 cycles, then 220 after session expiry. The window suite separately monitored observer cleanup and unrelated reads during dragging. Allocation and listener measurements cover those workloads; a long-duration renderer leak or user-perceived speech latency would require a different measurement.

The final axe report retained seven individual contrast entries needing inspection. The File Explorer ellipsis has an accessible button name; its computed ink/surface contrast was 15.48:1 light and 14.19:1 dark. The dark desktop heading and subtitle use an opaque surface at 15.20:1; the launcher button measured 14.19:1. The empty window layer is transparent and pointer-transparent. The two drawer utility labels measured 7.01:1 on the opaque drawer surface and can be reached by scrolling the drawer. The theme-token sweep included source, status, error and disabled text, selected items, control edges and focus. Its lowest tested normal-text ratios were 5.45:1 light and 6.01:1 dark. The audit targets WCAG 2.2 AA and does not establish formal conformance.

Self-review caught a separate saved-composer focus loss during readiness refresh after the first fix. Its read-only state now preserves focus through a completed run while the submission guard checks readiness. A regression also waits for the updated memory revision before requesting deletion. The final focused tests exercised actual native keyboard activation, focus restoration, IME guards, approval consequences and scoped settings validation. Authentication and permission tests passed against the existing backend boundary.

## Approval fixture shutdown

The Phase 7.12 run reported a Windows proactor connection reset during teardown followed by the loopback worker exceeding its 10-second join. Three consecutive reproduction attempts on the earlier bundle passed all four Approval Center tests each. The corrected build also passed the suite and related lifecycle tests. Inspection of the installed Python transport showed that a socket shutdown exception can precede transport detach. The old trace is compatible with that path. It does not prove which connection held that particular worker. No repeatable application lifecycle failure was demonstrated. The fixture still fails at ten seconds and now reports active connection/request counts and lifespan shutdown state to distinguish the next occurrence. The original timeout and assertions remain in effect.

## Reproduce on Windows

Start at the repository root with the project's installed Python environment, Node 24, Chrome and cached dependencies. Use PowerShell.

```powershell
Push-Location os_frontend
npm.cmd ci --offline
npm.cmd run build
npm.cmd run test:commands
npm.cmd run test:windows
Pop-Location
$phasePython = '.\llm-os\.venv\Scripts\python.exe'
& $phasePython -I -X utf8 docs/ui-audit/phase-7.13/verify.py
foreach ($suite in 'core','permissions','phase5','phase6','recovery','accessibility','onboarding','palette','settings','approvals','tasks','task-checklist','memory','files','assistant','browser') {
    & $phasePython -I -X utf8 llm-os/tests/smoke/verify_phase3.py $suite
    if ($LASTEXITCODE -ne 0) { throw "Failed suite $suite" }
}
& $phasePython -I -X utf8 docs/ui-audit/phase-7.03.1/verify.py --workflows-only
& $phasePython -I -X utf8 docs/ui-audit/phase-7.04/verify.py --workflows-only
.\llm-os\.venv\Scripts\ruff.exe check --no-cache llm-os/tests/smoke/phase713.py docs/ui-audit/phase-7.13/verify.py llm-os/tests/smoke/phase2.py llm-os/tests/smoke/verify_phase3.py
.\llm-os\.venv\Scripts\ruff.exe check --no-cache --select E9,F63,F7,F82 llm-os/nanobot
git diff --check
```

Use the existing captures for the earlier baseline. The verifier's --baseline option is intended only for a matching Phase 7.12 production bundle. The human fixture's --manual option serves synthetic data on a random loopback port; its startup and shutdown were exercised independently. [Exact Narrator, touch, keyboard and contrast-theme steps](../../../ACCESSIBILITY.md#manual-windows-and-touch-qualification)

Recommended commit message once independently accepted: `feat: improve desktop accessibility, keyboard focus and responsive layouts`.

## Changed files and rollback

| Location | Phase 7.13 files |
|---|---|
| os_frontend/src/components | Actions.tsx, ChatBar.tsx, ConversationManager.tsx, EvidencePanel.tsx, Pairing.tsx, Window.tsx, WindowManager.tsx, WorkspaceGuide.tsx, shell.css |
| os_frontend/src/components/apps | FileViewer.tsx, MemoryManager.tsx, SavedRuns.tsx, Settings.tsx, Terminal.tsx |
| os_frontend/src/styles and package metadata | controls.css, index.css, package.json and package-lock.json in os_frontend |
| Verification | llm-os/tests/smoke/phase2.py, verify_phase3.py and phase713.py; this directory's verify.py, before/after JSON and fixture screenshots |
| Documentation | ACCESSIBILITY.md, PROJECT_MASTER_PLAN.md, PHASE7_UI_UX_MASTER_PLAN.md, DESIGN_SYSTEM.md, UI_POLISH_BACKLOG.md, this README and ACCEPTANCE.md |

Several affected files also contain earlier uncommitted Phase 7 work. For rollback, first preserve the working tree. Use the editor's local history or a saved pre-7.13 working copy to restore only the component, style and test hunks described above. Revert the axe development dependency and its lockfile entry together if removing the verifier. Keep the earlier phase files and the acceptance history. Rebuild and rerun the affected isolated suites. A whole-file checkout from the last Git checkpoint would also remove earlier phases. Review any rollback against the acceptance table before advancing.
