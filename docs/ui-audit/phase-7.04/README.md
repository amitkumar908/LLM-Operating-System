# Phase 7.04 · Window management and application launcher

**27 December 2026 · Functionally complete.** P07.03.1 is the accepted working design baseline. This subdivision implements desktop utilities, searchable launching and window lifecycle controls. The full Assistant continues to occupy its existing primary surface. [Launcher](launcher.png) · [Two snapped utilities](snapped-windows.png) · [Compact window](compact-window.png)

The current launcher also provides the universal command palette and scoped workspace search. [Current shortcuts and search coverage](../phase-7.11/README.md)

## Behavior and corrections

- **Open, switch and restore.** The desktop keeps one Settings window, one root Files window, and one window per launched file or directory identity. A repeated launch activates or restores that window. The taskbar derives the active window from the highest visible window in the stack. Minimized windows retain their mounted contents, including the selected directory. Closing a utility releases its view.
- **Geometry.** A single observer measures the desktop area below the shell header and above the taskbar. Dragging, resizing, maximizing and snapping use that area. Restoring a maximized window returns to its prior layout, including a snapped half. Floating bounds are constrained again after changes in viewport, rail width or browser zoom. Below 680 CSS pixels of desktop width, one utility occupies the available area.
- **Preferences and identity.** An explicit resize remembers only a numeric width and height, separately for Files and Settings. The client checks the stored pair and bounds the result against the current host. Window titles, paths, stack order and open windows live in the paired session. Refresh opens a fresh desktop after pairing. A session replacement clears utility instances and outstanding settings reads.
- **Launcher.** Open Launcher from the rail, desktop taskbar or workspace button. With focus on the desktop outside an editor, press **L**. Search supported app names, open utilities and the authorized workspace's root entries. The query field accepts Enter for the first match. Up/Down select results, Enter activates, and Escape dismisses and restores launcher focus to the originating control. Refresh files explicitly refreshes the listing.
- **Keyboard window controls.** Focus a floating title bar and use the arrows to move, or Shift+arrows to resize. Buttons provide snap left/right, maximize/restore, minimize and close. Press a selected snap button again to restore floating bounds. In the taskbar switcher, use Left/Right or Home/End, then Enter. Closing or minimizing the front utility activates the next visible window. When the final one closes, focus returns to the desktop launcher button.
- **Assistant and execution.** Minimize Assistant opens Desktop and keeps the single saved conversation and run watcher mounted. Restore Assistant returns to the same conversation. The user must explicitly cancel a run to stop execution. A pending approval uses the existing modal dialog and decision API.

The previous implementation used browser dimensions and a fixed taskbar estimate, unmounted content on minimize and sometimes counted a minimized window as active. The store now separates preferred floating bounds, current layout, minimized state and stacking order. Pointer capture is released by the browser on completion or cancellation. Stable window elements keep capture across activation. Unchanged utility content can skip rendering during another window's movement.

## Verified results

| Check | Result |
|---|---|
| TypeScript and production Vite build | Passed with the installed Node 24 toolchain. |
| Window store | 7 tests passed. Coverage includes duplicate identity, stale IDs, bounds, odd-width snapping, restoration, invalid preferences, and unchanged records and stack identity during movement. |
| Installed Chrome window and launcher integration | Passed pointer and keyboard movement, resizing, snap/maximize restoration, repeated open/close/minimize cycles, search, keyboard activation, focus return, long filenames and independent utility state. |
| Existing shell and protocol regressions | All 22 existing shell workflows passed. All 13 browser and protocol tests passed. |
| Backend | 475 passed, one existing optional Matrix skip. |
| Responsive and zoom | All eight specified sizes passed containment checks for the window and all visible title-bar controls. At native 200% zoom, Chrome reported a 674×336 CSS viewport. Minimize, restore and close succeeded. |
| Execution and session boundaries | One synthetic provider invocation and one durable run through minimize, utility resizing, switching, cancellation and refresh. Rejected approval preserved disk state. A disconnected desktop still minimized and restored its existing window. Restart on the same origin required pairing and removed the old workspace's windows, launcher entries and inaccessible conversation. |
| Activity and cleanup | Reopening and restoring the loaded preview caused zero additional workspace reads. The desktop observer count dropped to zero when leaving Desktop and returned to one when revisiting. With ten windows open, dragging one through 12 pointer steps produced zero workspace requests and 36.74 ms of renderer task time in this sample. |
| Whitespace | Git diff check and whitespace checks on new source and audit text passed. |

The primary window session recorded zero off-origin requests, page exceptions, console errors or failed HTTP responses. Offline and expired-session behavior was tested separately using a stopped server and a replacement workspace. All fixtures used temporary directories and local providers. The drag measurement is a single observation. [Raw measurements](results.json)

### Reproduction

With the project's installed Node 24 and Python environment, run from the repository root:

```powershell
Push-Location os_frontend
npm run build
npm run test:windows
Pop-Location
.\llm-os\.venv\Scripts\python.exe -I -X utf8 docs/ui-audit/phase-7.04/verify.py
.\llm-os\.venv\Scripts\python.exe -I -X utf8 docs/ui-audit/phase-7.03.1/verify.py --workflows-only
.\llm-os\.venv\Scripts\python.exe -I -X utf8 llm-os/tests/smoke/verify_phase3.py browser
.\llm-os\.venv\Scripts\python.exe -I -X utf8 llm-os/tests/smoke/verify_phase3.py core
git diff --check
```

## Files changed for this subdivision

| Area | Paths |
|---|---|
| State and session lifecycle | `os_frontend/src/stores/windowStore.ts`, `os_frontend/src/stores/configStore.ts`, `os_frontend/src/App.tsx` |
| Shell and desktop | `AppShell.tsx`, `ApplicationLauncher.tsx`, `Desktop.tsx`, `DesktopTools.tsx`, `Taskbar.tsx`, `Window.tsx`, `WindowManager.tsx` and `shell.css` under `os_frontend/src/components/` |
| Shared file type handling | `os_frontend/src/components/workspaceFiles.ts`, `os_frontend/src/components/apps/FileViewer.tsx` |
| Verification | `os_frontend/package.json`, `os_frontend/tests/windows.test.mjs`, `docs/ui-audit/phase-7.03.1/verify.py` (workflow-only mode), and this directory's verification script, raw results and three frames |
| Planning | `PROJECT_MASTER_PLAN.md`, `PHASE7_UI_UX_MASTER_PLAN.md`, `UI_POLISH_BACKLOG.md`, and this report |

## Handoff

Floating utilities are browser-local. Snapping supports the left and right halves via the title-bar controls. Launcher search covers application names, open windows and root workspace entries. Nested directory navigation stays in Files. Re-pairing restores authorized conversation/run identity through the existing server API. Numerical size preferences survive refresh independently of the workspace.

P07.05 can reuse the single Assistant, selected conversation, idempotent submission and run restoration. Its implementation awaits separate authorization. Optional cosmetics and external visual review are deferred until functional implementation is complete. P04.03 remains mandatory at P10.02 under its original thresholds. [Polish backlog](../../../UI_POLISH_BACKLOG.md)
