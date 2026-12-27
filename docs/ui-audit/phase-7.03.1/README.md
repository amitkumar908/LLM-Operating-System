# P07.03.1 · Conversation workspace visual review

**27 December 2026.** This iteration addresses the owner's external review of the Phase 7.03 desktop. The saved Assistant now has one title, a continuous working surface and a reading column aligned with its composer. The existing desktop launcher, settings, approval and durable execution workflows remain available.

[Desktop comparison](compare-desktop.png) · [Source comparison](compare-source.png) · [Phone comparison](compare-mobile.png) · [Full contact sheet](contact-sheet.png)

## Before and after

Before editing, the P07.03 production application was opened and paired in installed Chrome with a disposable workspace. Its content header, conversation title and selector repeated information. The form extended across the available screen, and the evidence pane had little visual connection to the answer. The [preflight frame](before-live.png), [original shell captures](../phase-7.03/contact-sheet.png) and [approved Concept C](../concepts/c.png) were the visual references.

| Area | Change |
|---|---|
| Shell and navigation | The rail carries the local product mark, New chat, applications and six real recent chats. Settings and Desktop sit at the bottom. Collapsing the rail preserves named icon controls. Small screens use a keyboard-accessible drawer. |
| Conversation identity | The title opens the full authenticated conversation list, including temporary mode. The same selection drives the rail, history and run client. Creation is explicit in a named dialog. A remembered conversation ID is validated against the current workspace. |
| Reading | User messages use a restrained tinted surface. Assistant replies have an author mark, separate paragraphs and local system typography. The conversation and composer share an 832px column. Code and simple tables can expand to 1040px and scroll independently. A reader who has scrolled back can visit Files and return to the same position. |
| Composer | A growing multiline field, document mode, file picker and Send or Stop share one surface. Enter submits, Shift+Enter inserts a line break, and IME composition does not submit. The file picker accepts a relative path and offers names from the authenticated workspace directory listing. Index feedback distinguishes an actual change from an unchanged or unavailable file. |
| Runs and evidence | Errors and evidence assessments stay visible. The run ID and event list are behind Execution details. Source buttons show the resolved filename and actual line range. Opening one rechecks the source version. The inspector includes the quote, location, time-of-inspection status, copy, open document and navigation when several sources exist. |
| Laptop and phone | The central column adapts to the evidence dock. On a phone, one header contains navigation, the title menu, New chat and status. The composer has its own space below the scrolling transcript. Evidence opens as a sheet and Escape restores focus to the citation. |

The recent list uses creation order, which the existing API provides. Opening an older chat does not change that order. The indexed-file chip records a successful index change. Document mode searches across the workspace index. Full document access uses the same authenticated Files viewer. Clipboard access occurs only when the user presses Copy excerpt and reports a failure if the browser denies the write.

## Rendered screens

| Review | Captures |
|---|---|
| Conversation | [Light](01-desktop-light.png) · [Dark](02-desktop-dark.png) · [Empty workspace](03-assistant-empty.png) · [Multi-turn](04-assistant-conversation.png) · [New chat](05-new-chat.png) |
| Writing and sources | [Composer with a draft](06-composer.png) · [Document picker](07-document-picker.png) · [Document mode](08-document-mode.png) · [Source inspection](09-source-evidence.png) |
| Navigation and runs | [Conversation history](10-conversation-history.png) · [Running task and Stop](11-active-task.png) · [Expanded execution details](20-execution-details.png) · [Collapsed sidebar](12-collapsed-sidebar.png) |
| Readiness | [Model unavailable](13-model-unavailable.png) · [Disconnected backend](connection-interrupted.png) |
| Sizes and accessibility | [1366×768 laptop](14-laptop-1366.png) · [768px tablet](15-tablet.png) · [390px phone](16-mobile.png) · [360px phone](17-mobile-360.png) · [Keyboard focus](18-keyboard-focus.png) · [Native 200% zoom](19-native-zoom.png) |

## Verification

The frontend uses the real loopback API with an isolated workspace and offline providers. The browser checks cover the previous 22 workflows, including pairing, resume after refresh, owning-workspace validation, no duplicate records, task cancellation, evidence and server interruption. They also exercise the title dialog, recent-chat selection, draft composition, indexing suggestions, opening a cited file, long-transcript navigation, code and table rendering. The browser and protocol regressions separately cover approval effects, session replacement and lost-receipt idempotency.

Reproduction uses Node 24, the existing frontend dependencies, the project Python environment and installed Chrome. Build with `npm run build` in `os_frontend`. From the repository root run `docs/ui-audit/phase-7.03.1/zoom.py` and then `docs/ui-audit/phase-7.03.1/verify.py` with the project interpreter and `-I -X utf8`. The zoom step captures the actual Chrome viewport for the contact sheet. Run the backend and browser suites with `llm-os/tests/smoke/verify_phase3.py core` and `llm-os/tests/smoke/verify_phase3.py browser`.

## Measurements

The five cold contexts measure paint on the pairing page and heap after opening the saved Assistant. Each short idle sample spans five seconds. A separate observation stays idle for over a minute to include readiness polls. All sizes use the same per-asset gzip method as the previous shell. [Final samples and computed contrast](measurements.json) · [Native browser zoom](native-zoom.json) · [P07.03 samples](../phase-7.03/measurements.json)

**Final checks.** The complete backend suite passed 475 tests, with the existing optional Matrix skip. All 13 browser and protocol tests passed. TypeScript, the production Vite build and Git whitespace checks passed. Installed Chrome exercised all eight requested sizes, from 1920×1080 to 360×800. Each measured page fit its width and the composer remained visible. Native 200% zoom produced a 674×336 CSS viewport. The text field accepted typing and the drawer opened Files.

The rendered source excerpt measured 15.48:1 in light mode and 14.19:1 in dark mode. Selected navigation measured 5.63:1 and 6.01:1. Keyboard checks covered selection, Enter, Escape, modal focus return, document mode and reduced motion. The synthetic composition event did not submit a run. Chrome recorded 0 off-origin application requests and 0 uncaught page errors. Reopening a deleted chat produced the expected 404, cleared the selected ID and removed its history option. The disconnect check stopped the backend and observed a refused health request.

| Production metric | P07.03 | P07.03.1 |
|---|---:|---:|
| Initial JavaScript, gzip | 67,968 B | 69,346 B |
| JavaScript through paired Assistant, gzip | 72,666 B | 75,394 B |
| CSS, gzip | 5,532 B | 6,920 B |
| Median first contentful paint | 76 ms | 96 ms |
| Median idle JS heap | 3.55 MiB | 3.55 MiB |
| Median renderer task time, five-second window | 0.011% | 0.015% |

The longer 61.0-second idle observation included 4 readiness requests and 0.020% renderer task time. The new conversation controls and message/source layouts increased initial JavaScript by 1,378 bytes and CSS by 1,388 bytes compressed. Secondary applications still load on demand. The build adds no dependency or remote font. Paint is a five-sample local observation. Heap measures renderer JavaScript only.

## Scope for review

Visual sign-off belongs to the owner. Physical touch, a platform IME and screen-reader walkthroughs remain unverified. The source's current-at-inspection label records its last authorized read. Clipboard permission and operating-system behavior can vary. Stored answers retain their original attribution text. A transcript displays the existing latest-history window of 100 messages. Cross-conversation task management and a full document library remain in their assigned subdivisions.

After external visual approval and separate authorization, P07.04 can address window arrangement by keyboard, focus restoration after close/minimize and recovery of window bounds after a viewport change. P07.05 and P07.06 should reuse the implemented composer, recent history and evidence controls. Memory remains P07.07 and the complete task manager remains P07.08. P04.03 remains mandatory for Phase 10 release at the original thresholds.
