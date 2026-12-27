# Phase 7.03 · Desktop shell and workspace navigation

**27 December 2026 · P07.03 baseline.** The owner reviewed these frames and authorized P07.03.1. The current interface and final review evidence are recorded in the [visual refinement report](docs/ui-audit/phase-7.03.1/README.md). After pairing, the user lands in the saved Assistant. They can open a document, return to the same conversation, inspect a citation and cancel a running task without going through a floating Terminal. The previous desktop remains available under Desktop. [Desktop comparison](docs/ui-audit/phase-7.03/15-before-after-comparison.png) · [Full contact sheet](docs/ui-audit/phase-7.03/contact-sheet.png)

## From the running desktop to Concept C

The pre-implementation check opened the paired P07.02 desktop and Terminal in installed Chrome against a disposable workspace. The landscape, centered launcher and temporary desktop chat had stronger visual prominence than the saved conversation selector. The P07.02 typography, semantic colors and citation contrast worked in the component reference. The missing hierarchy was between applications. [Original desktop](docs/ui-audit/phase-7.03/baseline-desktop.png) · [Original Terminal](docs/ui-audit/phase-7.03/baseline-terminal.png) · [Concept C](docs/ui-audit/concepts/c.png)

The implemented desktop adopts C's compact dark header, left rail, broad central surface and optional evidence pane. Header and rail share one stroke-icon family. The selected destination uses a tinted surface in both themes. A restrained CSS diagonal makes the canvas visible around the document without fetching a wallpaper. The actual header shows the workspace and measured service readiness. The concept's command field and permanent application shortcuts were omitted because the corresponding workflows do not yet exist.

## Components and state ownership

| Responsibility | Implementation | Lifetime and behavior |
|---|---|---|
| Pairing and session boundary | App, Pairing and the existing same-origin API client | The bearer token stays in memory. Expiry unmounts the shell and clears the window and config stores. Refresh requires pairing. |
| Navigation and readiness | New AppShell and shell.css, shared icons in ui/controls.tsx | React owns the active destination. Unvisited secondary applications load on demand. Visited views retain their state within the paired session. Only the rail preference is new in local storage. Appearance keeps the P07.02 preference. |
| Assistant, conversation and task | Existing Terminal and SavedRuns | A successful authenticated conversation listing validates the tab's remembered ID. New saved conversation is explicit. The conversation selector also offers temporary chat. The server owns messages, events and run status. Tasks appears when the selected conversation has a known run and reuses its watcher and cancellation control. |
| Files | Existing FileViewer adapted for inline and window use | The selected directory or preview survives a trip to Assistant. Workspace read and download continue through the authorized API. Superseded and unmounted reads are aborted. |
| Context | New EvidencePanel and the shell context host | A successful citation read supplies path, excerpt and line bounds. Opening the source keeps the answer and composer in place. Dismissal returns focus to the originating citation. Changing scope discards the open evidence. |
| Settings and approvals | Existing Settings, Appearance and Actions | Configured profiles retain the settings editor. Read-only profiles expose appearance and identify server-managed configuration. Approvals opens the existing review dialog and preserves its confirmation rules. |
| Existing windows | New DesktopTools plus Desktop, Taskbar, Window and the existing Zustand window manager | The Desktop destination retains floating utilities, application switching and temporary quick chat. Its Terminal launcher goes to the same Assistant. The shell owns readiness across destinations. |

The tab retains the existing opaque conversation ID and per-conversation client request key for recovery. The server checks ownership when restoring history or a run. The client never uses an old ID alone as permission to display a transcript. Switching applications keeps drafts in memory. Neither source text, file contents, drafts nor tokens are written by the shell to persistent browser storage. Memory navigation remains deferred to its dedicated subdivision. Tasks currently exposes the selected conversation's run, and a workspace-wide queue remains deferred.

### Readiness contract

The authenticated request `GET /health?workspace=true` adds the available workspace's basename and an availability flag after checking the existing workspace boundary. An inaccessible or replaced root returns a null name. The original health response stays compatible for existing clients. The shell schedules one check every 15 seconds while visible. Visibility and network changes can trigger an earlier check. In-flight reads cannot overlap.

Pairing identifies the authentication-required state. The paired header distinguishes connecting, connected and interrupted states. Model readiness uses the backend's agent-ready flag and health status. Live inference qualification is tracked separately at P04.03. A failed check sets model and workspace status to unknown. The separate workspace label reports whether the pinned workspace is actually available. [API contract](API_REFERENCE.md) · [Disconnected browser frame](docs/ui-audit/phase-7.03/connection-interrupted.png)

## Responsive layout and accessibility

Above 68rem, the rail can collapse and an open source docks beside the main surface. Up to 68rem, the source opens as a modal. Below 48rem, navigation becomes a native drawer and the source uses the phone width. Long workspace names truncate in the header and reveal their full value on hover. Source paths and excerpts wrap. The transcript scrolls independently of the composer.

Chrome measured 1920×1080, 1536×864, 1366×768, 1280×720, 1024×768, 768×1024 and 390×844. At each size the page fit the viewport, the visible controls stayed within its horizontal bounds and the composer bottom was on screen. At 1366×768 it was at 728 CSS pixels. At 390×844 it was at 827 CSS pixels. Keyboard checks exercised navigation, visible focus, Enter activation, Escape and focus return from the source, approval dialog and mobile drawer. Landmarks, named icon buttons, current-page semantics and a skip link are present in the shell. A long workspace name and a mixed Latin/Devanagari filename were exercised. The shell harness checked that the focused control turned off animation and transitions under reduced motion. A separate Chrome profile tested the browser's own 200% page zoom. That exposed a clipped composer at a 674×336 CSS viewport. Compact header and title spacing corrected it. On retest the composer accepted typed text and ended at 319 pixels, the page fit its 674-pixel width, and the drawer opened Files. [Native zoom measurement](docs/ui-audit/phase-7.03/native-zoom.json).

| Rendered text | Light | Dark |
|---|---:|---:|
| Source excerpt | 15.48:1 | 14.19:1 |
| Current navigation destination | 5.63:1 | 6.01:1 |

Physical touch interaction, Windows screen readers and comprehensive assistive-technology coverage remain open. [Computed colors, viewport geometry and sample values](docs/ui-audit/phase-7.03/measurements.json)

## Performance on the local laptop

Five fresh Chrome contexts loaded the production build over loopback. Paint covers initial startup through the first paint of the pairing screen. After pairing, each sample recorded five seconds of idle renderer task time and used JavaScript heap. Gzip sizes are sums of independently compressed static assets. The paired startup measurement includes the lazy Assistant chunk. It excludes unvisited destinations.

| Metric | P07.02 | P07.03 | Change |
|---|---:|---:|---:|
| Initial JavaScript, gzip | 69,423 B | 67,968 B | −1,455 B |
| JavaScript through paired Assistant, gzip | — | 72,666 B | 4,698 B fetched after initial startup |
| CSS, gzip | 3,914 B | 5,532 B | +1,618 B |
| Median first contentful paint | 92 ms | 76 ms | −16 ms |
| Median used JS heap at idle | 3.43 MiB | 3.55 MiB | +0.12 MiB |
| Median renderer task time at idle | 0.161% | 0.011% | −0.150 percentage points |

Desktop utilities load on demand. The responsive shell, drawer and evidence layouts account for additional CSS. The paired shell no longer mounts the desktop clock and separate taskbar readiness poll. This five-second idle observation is shorter than the 15-second readiness interval. It does not estimate CPU use during an active run or total machine RAM. The five final paint samples ranged from 76 to 88 ms. An earlier build produced one 1,984 ms sample, so the observed median improvement should not be treated as a startup guarantee. None of the five startups requested an image, webfont or off-origin application resource. [Raw samples](docs/ui-audit/phase-7.03/measurements.json) · [Previous measurements](DESIGN_SYSTEM.md)

## Verification on the final implementation

| Check | Result |
|---|---|
| TypeScript project build and Vite production build | Passed with the project's installed Node 24 toolchain. |
| Backend | 475 passed, one existing optional Matrix skip. Includes the new unavailable-workspace readiness regression. |
| Existing browser and protocol suite | 13 passed. Includes pairing, session replacement and refresh, server restart and a different workspace on the same origin, configured/read-only settings, file tool protocol, approvals and disk effects, durable cancellation and lost-receipt idempotency. |
| P07.03 workflows | All 22 requested scenarios exercised against a running backend and installed Chrome in disposable workspaces. Saved selection, file preview, source text, task restoration, cancellation and record counts were checked against actual data. |
| Network | Zero off-origin application requests, uncaught page errors or failed HTTP status responses. The workflow trace contains one cancelled conversation-history fetch. The disconnect test stopped its local server and observed the expected refused health request and browser resource error. |
| Whitespace | Git diff check passed. New source and audit text were checked for trailing whitespace. |
| Visual review | Inspected the 15 numbered frames and the assembled contact sheet. Both themes retain readable source text. The phone keeps one primary surface. The laptop keeps the composer visible beneath the transcript. |

The verification provider runs only inside the isolated test application. It supplies deterministic text and can pause a task until cancellation. Authentication, indexing, citation resolution, history, run storage, approvals and lifecycle APIs execute normally. The verification did not invoke a live model.

To reproduce on Windows, build the frontend in `os_frontend` with Node 24 using `npm run build`. With the project's Python environment and Chrome installed, run these commands from the repository root. The preflight script targets a **P07.02 build** and is only for regenerating the old reference frames.

```powershell
.\llm-os\.venv\Scripts\python.exe -I -X utf8 docs/ui-audit/phase-7.03/verify.py
.\llm-os\.venv\Scripts\python.exe -I -X utf8 docs/ui-audit/phase-7.03/zoom.py
.\llm-os\.venv\Scripts\python.exe -I -X utf8 llm-os/tests/smoke/verify_phase3.py browser
.\llm-os\.venv\Scripts\python.exe -I -X utf8 llm-os/tests/smoke/verify_phase3.py core
git diff --check
```

## Screenshot inventory

| Workflow | Rendered frames |
|---|---|
| Desktop and Assistant | [01 · Light](docs/ui-audit/phase-7.03/01-desktop-light.png) · [02 · Dark](docs/ui-audit/phase-7.03/02-desktop-dark.png) · [03 · Empty](docs/ui-audit/phase-7.03/03-assistant-empty.png) · [04 · Conversation](docs/ui-audit/phase-7.03/04-assistant-conversation.png) |
| Navigation and evidence | [05 · Expanded](docs/ui-audit/phase-7.03/05-navigation-expanded.png) · [06 · Collapsed](docs/ui-audit/phase-7.03/06-navigation-collapsed.png) · [07 · Source context](docs/ui-audit/phase-7.03/07-source-context-panel.png) · [08 · Files](docs/ui-audit/phase-7.03/08-file-workspace.png) |
| Readiness and execution | [09 · Model unavailable](docs/ui-audit/phase-7.03/09-model-unavailable.png) · [10 · Running task](docs/ui-audit/phase-7.03/10-task-in-progress.png) |
| Screen sizes and keyboard | [11 · Laptop](docs/ui-audit/phase-7.03/11-laptop-1366.png) · [12 · Tablet](docs/ui-audit/phase-7.03/12-tablet-layout.png) · [13 · Phone](docs/ui-audit/phase-7.03/13-mobile-layout.png) · [14 · Focus](docs/ui-audit/phase-7.03/14-keyboard-focus.png) |
| Design comparison | [15 · Previous desktop, implemented shell and Concept C](docs/ui-audit/phase-7.03/15-before-after-comparison.png) · [High-resolution contact sheet](docs/ui-audit/phase-7.03/contact-sheet.png) |

## Handoff to visual review

Review the rail density, transcript space, citation dock width and narrow-screen drawer using the frames above. The shell provides minimum containment for legacy windows. P07.04 should establish keyboard move/resize, restore focus after minimizing or closing, and recover saved bounds after viewport changes. Verify these against Desktop tools as well as the Assistant entry. The complete Assistant redesign belongs to P07.05. P07.04 awaits separate authorization. P04.03 remains a mandatory P10.02 release gate under its original thresholds.

## P07.03.1 handoff

The shell now owns one shared conversation selection for the rail, title menu and existing run client. The latest six entries come from the authenticated conversation list in creation order. Changing workspace revalidates the remembered ID. The run client still owns submission receipts, cancellation and restoration. The source control resolves a versioned citation for its label and checks it again when opened. Opening the full file uses the existing authenticated Files viewer. The refinement introduces no backend API or provider change. [Comparisons, checks and remaining work](docs/ui-audit/phase-7.03.1/README.md).
