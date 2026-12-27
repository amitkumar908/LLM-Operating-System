# Phase 7 UI/UX master plan

**28 December 2026 · P07.12 onboarding and notifications verified 50/50 · P07.03.1 accepted baseline.** Evaluated the working Windows desktop at Phase 6 checkpoint 544295d75f39cc3ae890466218ef4d22ae94bfe5. The P07.01 audit below records the original interface. P07.02 corrected the original **1.11:1** citation contrast to **15.48:1 light** and **14.19:1 dark**. The P07.03 Assistant composer fits all seven measured viewports. P07.04 verified floating-window arrangement on eight viewport sizes and at native 200% zoom. P07.05 verified saved conversations, recovery and document-scoped answers in the running application. [Approval Center and workspace task history](docs/ui-audit/phase-7.09/README.md). [Task Manager qualification](docs/ui-audit/phase-7.08/README.md). [Memory qualification](docs/ui-audit/phase-7.07/README.md). [Files qualification](docs/ui-audit/phase-7.06/README.md). [Assistant qualification](docs/ui-audit/phase-7.05/README.md). [Window qualification](docs/ui-audit/phase-7.04/README.md). [Desktop shell and visual evidence](PHASE7_DESKTOP_SHELL.md). [Implemented design system](DESIGN_SYSTEM.md).

## 1. Product vision

Give the owner one place to ask a question, see what a local task did, verify its evidence and decide what may change. Keep a sense of a desktop through window switching and side-by-side reading. A user opening the workspace should be able to start or resume real work immediately. The local trust boundary, temporary versus saved work and the scope of each approval should be visible where decisions happen.

## 2. Target users

| User and situation | Success looks like |
|---|---|
| Owner opening a local installation on a 16 GB laptop | Can pair from the server terminal, recognize the active workspace, distinguish runtime availability from model readiness and begin work. |
| Knowledge worker comparing project documents | Can open a relative path from a search result, verify the quoted lines and resume the question after closing the interface. |
| Operator supervising an asynchronous task | Can recover a run after a lost response, understand an uncertain outcome and decide a rehearsal change exactly once. |
| Keyboard or magnifier user, including a laptop user at 200% zoom | Can reach the same actions in an orderly single view, with visible focus and legible evidence. |

## 3. Existing interface inventory

Evidence comes from the actual browser, the complete React entry points and stores under os_frontend/src, and the mounted FastAPI routes under llm-os/nanobot/api. “UI” means exercised through the paired browser, “Backend only” indicates a contract without a corresponding control, and “Partial” identifies a specific gap. “Demo” describes decorative representation. “Unsupported” means there is no corresponding current product contract. “Planned” identifies a proposed Phase 7 interaction.

| Capability | Classification | Evidence and boundary |
|---|---|---|
| Startup, code pairing, open workspace | UI | Password entry, server-issued code, real session, fresh pairing on reload (01–02, 15). The token lives in memory. |
| Workspace selection and identity | Partial | Existing runtime supplies the root. Browser lists its entries. Arbitrary directory switching has no API. |
| Desktop, app launcher, clock and task switching | UI | Workspace launcher opens Terminal, Settings and root entries. Task pills switch or restore windows (02–05, 17). |
| Drag, resize, maximize/restore, minimize/restore, close | UI | Pointer movement and resize measured. Maximize, restore, minimize, reopen and close exercised. Small-screen geometry fails (§18). |
| Robot badge, two avatars | Demo | Static elements in Desktop and Taskbar. They carry no presence or account information. |
| Temporary assistant and Terminal prompts | UI | Quick chat has a loading and answer panel (07–08). Terminal has a separate temporary prompt view (09). Both use /execute. |
| Shell command execution | Unsupported | Terminal is an AI prompt client. The permissions view explicitly describes shell execution as disabled (26). |
| Conversation creation, switch, reload and resume | UI | Native title prompt, saved selector, messages and last run restored after re-pair (10–15). |
| Complete history management | Backend only | Rename, delete and export plus paginated message retrieval exist. SavedRuns reads up to 100 recent messages without a full history browser. |
| Authorized file navigation, text preview and download | UI | Breadcrumb traversal, separate preview, empty directory and 16-byte synthetic binary download exercised (04–06). |
| Index a document, ask grounded question, inspect citation | UI | Manually entered path, checked document mode, indexed, submitted, opened returned reference (13–14). |
| Document search and index removal | Backend only | Search, excerpts, line bounds and removal contracts exist. No dedicated search surface or unindex control. |
| Conversation memory management | Backend only | Scoped review, add, revise with version, set expiry and delete available. No memory application. |
| Durable run, progress, cancellation and recovery | UI | Events, cancel and latest associated run are visible in SavedRuns (11–15). |
| Task history and queue | Partial | Per-conversation paginated run listing exists. UI recovers by last client ID. No complete task list or system-wide queue endpoint. |
| Rehearsal create/edit/rename and approvals | UI | Preview, approve and reject exercised for create/edit (18–22). A separate browser check cancelled one rename preview and approved a fresh one, then verified file identity and bytes in the disposable workspace. Integration choices are visible; no external integration was exercised. |
| Audit and recoverable pending approval | Partial | Current Actions can recover a known rehearsal run from the tab. Read audit exists. No workspace-wide pending approval discovery. |
| Configuration and permissions | Partial | In configured profile, model limits save and reload, credential replacement, permission and connector text exist (23–27). Read-only profile shows an error (16). Model menu is a preset list plus custom text. |
| Readiness and feedback | Partial | Health dot, inline errors, loading fallback, dialog status and transient settings notices. The initial audit predates the [Phase 7.12 Notification Center](docs/ui-audit/phase-7.12/README.md). |
| Keyboard interaction | Partial | Enter submits, Shift+Enter inserts a newline, native dialog supports Tab and Escape. File rows are pointer-only. Launcher stays open on Escape. |
| Token streaming, global job subscription, OS account switching | Unsupported | Current client uses request/response and cursor polling. Avatars do not select users. |
| Integrated Assistant, command palette, adaptive single pane, scoped task and memory applications | Planned | Design studies only. No new production route or behavior in this phase. |

The product contract baseline is documented in [Phase 6 acceptance](PHASE6_ACCEPTANCE.md), [execution architecture](EXECUTION_ARCHITECTURE.md), [API reference](API_REFERENCE.md), [database design](DATABASE_DESIGN.md), [memory architecture](MEMORY_ARCHITECTURE.md), [grounding evaluation](PHASE61_GROUNDING.md), [security model](llm-os/SECURITY.md) and [Windows development instructions](README.md).

## 4. Current screenshot index

[All 28 workflow frames and seven layout captures](docs/ui-audit/before/index.md) · [Visual contact sheet](docs/ui-audit/before/contact-sheet.png). The index maps each screen to a real interaction and identifies missing screens. Both the Vite development desktop and the built desktop were opened in Chrome. Disposable roots, isolated configuration, real pairing and deterministic responses kept the evaluation repeatable. The approval test wrote only to the synthetic rehearsal workspace. See [capture script](docs/ui-audit/capture.py), [interaction probes](docs/ui-audit/inspect_layout.py) and [measured results](docs/ui-audit/before/observations.json).

## 5. Existing UI limitations

The mountain desktop is recognizable and the simple task pills work. The hierarchy is upside down. A 100px welcome title occupies the center while the durable assistant is inside Terminal. The lower bar contains an additional composer, avatars, a tiny Actions control, a clock, a health dot and Settings. The taskbar changes width as windows accumulate. The dark Terminal, translucent launcher, light Settings and native approval form use different conventions for the same levels of text and actions. The approval dialog's before/after text and explicit expiry are worth retaining. The source viewer's contrast is the clearest example of a visual fault undermining a verified backend feature. See [desktop](docs/ui-audit/before/02-desktop.png), [source](docs/ui-audit/before/14-source.png) and [approval](docs/ui-audit/before/21-edit-before-after.png).

## 6. User journey analysis

| Journey and entry | Existing steps and friction | Proposed flow | Contract and recovery | Acceptance |
|---|---|---|---|---|
| First use · launch | Enter code, land on wallpaper, find launcher. Workspace selection happened at startup. Readiness is in a hover title. | Pair → identify the startup-authorized workspace → see runtime/model state → open Files or Assistant. Give terminal instructions when changing roots would require restart. | POST /session, GET /workspace/files and /health. Invalid/expired code returns to the field. Unavailable model leaves browsing available. | Keyboard-only owner reaches the first useful action. No code, token or absolute path in history. |
| Document intelligence · Files | Find file, remember relative path, open saved Terminal, enable grounding, retype path, index, ask, open numbered source. | Select file → index selection → ask with document context → read answer status → open excerpt with path and lines. Search existing index separately. | /library/documents/index, /search and /citation under the same documents prefix, saved run APIs. Missing, changed or unauthorized source shows unavailable evidence. | Every selectable citation resolves from a backend reference. Unsupported or conflicting answers show their actual status. |
| Continuity · Assistant | Temporary is easy to enter. Saved requires selector and title prompt. Reload requires pairing again. | Explicit saved scope before send, recent conversations alongside transcript, alternate temporary mode. Reopen retained conversation after pairing. | /library/conversations and messages, client-key run lookup. Deleted conversation returns to list. A lost response triggers lookup before offering resubmit. | Reopen, page older history, resume once. Temporary chat is visibly separate. |
| Controlled edit · Approvals | Find taskbar Actions, enter operation and path manually, inspect form, approve or reject. Outcome remains inside dialog. | Start supported rehearsal from file context → compare target, consequence, before/after and deadline → decide → inspect durable outcome. | POST /actions, GET /runs/{rid}/approval, POST /actions/{rid}/{choice}, GET /runs/{rid}. Expiry/stale target requires fresh preview. Unknown outcome requires status lookup. | Rejection preserves original bytes. One explicit approval applies only its bound operation. |
| Task management · send | Latest run/status and events sit below conversation controls. No browsable run list. | Task appears in conversation-scoped Tasks → expand ordered events → cancel if active → inspect final state after reload. | Submit/list under /conversations/{cid}/runs, status/events/cancel under /runs/{rid}. On disconnect retain cursor and reconcile status. | No fabricated percent. Cancelling stays visible until a terminal response. Reconnect never runs a task twice. |
| Memory · selected conversation | No current UI. A user cannot inspect or correct retained facts here. | Open Memory for this conversation → review provenance → edit fact or expiry → save revision, or confirm deletion. | GET/POST /library/conversations/{cid}/memory, PATCH/DELETE item. Revision conflict reloads current record and preserves proposed edit for review. | Refresh reflects server state. Expired information stops participating according to retention policy. A second conversation stays isolated. |
| Settings · navigation | Open gear, discover which profile supports config, choose preset/custom model, save, then hot reload. Readiness is elsewhere. | Show runtime, configured model and supported controls together. Separate “Save” and “Apply supported changes”; show fields requiring restart. | GET/PUT /config, POST /config/reload, GET /health. Config unavailable explains profile bounds. Failed apply preserves saved-versus-active distinction. | Correct control availability in both profiles, no credential round trip to screen and no model call just to open Settings. |

## 7. Prioritized usability issues

P0 blocks a core task or access to its evidence. P1 creates a substantial barrier. P2 concerns clarity or maintenance. S/M/L indicate relative implementation effort. Paths below are relative to os_frontend/src unless otherwise indicated.

| ID · priority/size | Observed behavior, location and impact | Improvement and verification |
|---|---|---|
| F1 · P0/S | In 14, the returned excerpt inherits #1a1a2e over #0d1117 in components/apps/SavedRuns.tsx and styles/index.css. At 1.11:1 a sighted reader can miss the evidence completely. | Assign explicit foreground/surface tokens to messages, native controls, status and excerpt. Check computed contrast, selection, keyboard focus and both themes. |
| F2 · P0/M | Restored 720px Terminal extends beyond 1024px and almost entirely off a 390px screen. Even a fresh phone session has x=36 and width=720. Window.tsx, stores/windowStore.ts and Taskbar.tsx. Clipped actions cannot be recovered by horizontal page scrolling. | Clamp on open, drag, restore and viewport change. Use a single active surface below tablet width. Check coordinates, tab reachability and actual activation at all seven sizes. |
| F3 · P1/M | 02, 08–10, 15. ChatBar owns a temporary transcript. Durable mode is concealed in Terminal. A user can submit successfully and expect to recover a conversation they never saved. | One assistant entry with explicit persistence choice, history and consistent composer. Test temporary, saved and re-paired journeys independently. |
| F4 · P1/S | 03–05. FileViewer uses div rows with click and double-click handlers, no role or tab stop. Desktop launcher opens by keyboard but ignores Escape. | Use native links/buttons, one activation handler, keyboard dismissal and focus return. Complete a folder → preview → back journey without a pointer. |
| F5 · P1/M | 13–14. Manual path entry and “Open source 1” hide identity until lookup. Search and memory have API coverage but no discovery screen. | Carry the selected relative path into indexing; show resolved source metadata and actual excerpt. Test a changed file, no hits and a version conflict. |
| F6 · P1/M | 11–12, 15, 18–22. Events, recent run and approval outcome are split across two surfaces. A lost response can leave a user unsure whether to approve again. | Link run, event cursor, pending decision and latest durable outcome by ID. Test approval expiry, interrupted request, reload and terminal cancel. |
| F7 · P1/S | 02 versus 23. The Vite wallpaper renders. Built desktop requests /mountain-bg.jpg and receives 401; CSS has no session header. The pairing middleware permits bundled /assets/. | Bundle the approved image under /assets/ or draw a static CSS background. Keep the existing asset allowlist. Assert successful image decode in the built origin and denial of protected reads. |
| F8 · P1/M | 16, 23–27. Static model suggestions look like available installations. Save and reload have separate, transient responses. A non-configured profile opens an error view. | Label configured value, actual runtime readiness and capability limits independently. Exercise save-only, reload, missing config and offline states. |
| F9 · P2/M | 02–03, 17. Hero, emoji, photographic detail, gradients, shadow and glass compete with task control labels; window control glyphs and app icons use different sizing. Health relies on a small colored dot and title. | Use one icon family, visible connection text, compact title hierarchy and opaque reading surfaces. Inspect controls at zoom and in forced colors. |
| F10 · P1/M | 17. Windows focus through pointer z-order and unmount content on minimize. Local drafts and pending view state have different lifetimes across apps. Chat has its own draggable surface. | Keep safe drafts in a scoped in-memory controller until close; abort background reads and restore focus when switching. Verify draft survival on minimize and purge on session expiry. |
| F11 · P2/S | 19–22. Native modal containment works, but Approve and Reject have similar visual weight and the character-offset edit description requires comparison across long blocks. | Keep native dialog and explicit decision; emphasize exact target, changed lines and consequence. Test multiline and long path at 390px, initial focus and Escape semantics. |

## 8. Three proposed design concepts

All three depict the same synthetic Harbor question, answer and source at **1536 × 864**. They are isolated static studies. Navigation items, shortcuts and source positions illustrate the proposed interaction. [Side-by-side comparison](docs/ui-audit/concepts/comparison.png).

| | A · Modern Desktop AI | B · Professional AI Workspace | C · Hybrid AI Operating Environment |
|---|---|---|---|
| Preview | [Screen](docs/ui-audit/concepts/a.png) · [HTML](docs/ui-audit/concepts/a.html) | [Screen](docs/ui-audit/concepts/b.png) · [HTML](docs/ui-audit/concepts/b.html) | [Screen](docs/ui-audit/concepts/c.png) · [HTML](docs/ui-audit/concepts/c.html) |
| Visual philosophy / palette | Calm coast contours, paper #fffdf7, sage #d7dfd1, dark teal #265c63, ink #202f34. | Editorial reading surface #fffdfb, mist #f4f1ee, plum rail #322b33, accent #73446c. | Dark shell #192b38, canvas #e7edf0, paper #ffffff, ink #1a2533, focus on source in blue #245d86. |
| Typography / icons | Georgia heading and quote, Segoe UI controls. Small dock symbols paired with labels. | Georgia article title and quote, Segoe UI navigation. Consistent rail symbols with text. | Segoe UI for hierarchy, Georgia only for source quotation, Consolas shortcuts. Rail symbols plus persistent text. |
| Layout / navigation / apps | Foreground assistant and floating document on a quiet wallpaper. Compact dock switches apps. Launch the assistant, ask, open source beside it. | Persistent app rail, central transcript, attached evidence column. Move from Files to Assistant and inspect the source without covering the answer. | App rail and command entry frame a focused Assistant. Files, Memory, Tasks and Approvals have stable destinations. Open a cited source alongside the current window or pin it. |
| Window and narrow behavior | Free bounds on desktop. Stacked app switcher on small screens. | Fixed panes; inspector becomes an overlay on narrow screens. No free window geometry. | One main surface plus optional secondary window. Below 1024px use a drawer; below 768px use a back stack. |
| Strength / cost | Familiar desktop and visually distinctive wallpaper. Window placement and obscured controls require more management. Medium–high effort. | Fast scanning and simplest keyboard model. Less opportunity to work across independent floating apps. Lowest relative effort. | Retains desktop identity and makes durable work discoverable. Two navigation models need a shared focus and history controller. Highest initial coordination. |
| Accessibility / fit | Provide keyboard move/restore and a non-drag arrangement. Good for visual exploration. | Linear focus order and logical landmarks are easiest to maintain. Strong fit for document-heavy sessions. | Docked default keeps the main task accessible; explicit “Return to answer” needed after pinning. Best fit for demonstrating both supervised work and document evidence. |

## 9. Recommended visual direction

**Select C**, with Assistant open by default and a source inspector that initially docks alongside it. Make free movement optional. B is the lower-effort choice if reading and predictable navigation matter more than independent windows. A is appropriate if free window placement is the leading product requirement. C gives this project's verified question → run → source → decision workflow a recognizable identity without making users arrange windows before they can work.

## 10. Information architecture

Workspace contains Assistant (conversation list, transcript and evidence), Files (authorized tree, search and index actions), Memory (current conversation), Tasks (conversation-scoped runs), Approvals (known pending decisions and audit) and Settings (runtime, model, permissions). Surface the scope in headings. Global navigation selects a destination; in-app navigation selects a record. Keep advanced identifiers in expandable details.

## 11. Navigation design

Show the six destinations with stable names and a visible active indicator. Opening an excerpt preserves transcript and scroll position. Back returns to the originating message or file row. Session expiry resets privileged views. On a phone, use a labeled workspace menu with the current destination, then a single detail view with Back. Commands have ordinary visible menu equivalents.

## 12. Desktop architecture

Use a single AppShell with header, app navigation, work area and status region. Fit work area to available viewport after shell chrome. Keep primary work in one active surface. Open secondary evidence as an inspector first; allow a desktop user to pin it. Render wallpaper only on uncovered canvas. Show model readiness as text obtained from health and distinct from local service reachability.

## 13. Application window behavior

Keep existing app IDs, z-order and maximize/restore semantics on desktop. Constrain titlebar and controls to the usable work area, cap dimensions on resize, re-clamp stored bounds on display change and remove free movement in compact mode. Save prior bounds for maximize and restore. Return focus to the opener or app switcher on close. Minimize should preserve drafts in memory and suspend hidden work. A dirty settings close offers discard or return. Closing a view never implicitly cancels an accepted backend run.

## 14. Design system

Use semantic CSS custom properties at the shell root, shared by every app and dialog, with an explicit theme override and system default. Base spacing steps in CSS pixels are 4, 8, 12, 16, 24, 32 and 48. Standard controls use 8 × 12 padding, file rows 8 × 16, panels 16 or 24, dialogs 24. Use a 184–224px app rail and an optional 280–360px inspector. Target a 720 × 520 assistant window when space permits, a 560px file window and a 420–560px decision dialog constrained to the usable viewport. Keep a 16px viewport gutter on compact screens. Radii 6px for controls, 10px for panels and 14px for windows. Use flat embedded surfaces, one small shadow for floating windows and one stronger shadow with a scrim for modal dialogs. Most icons are 16px; navigation uses 20px. Icons sit inside larger activation targets.

## 15. Color palette

Proposed C tokens. Opaque foreground/surface pairs simplify contrast verification. Use outline, icon and text as well as color for selected, critical and pending states.

| Role | Light | Dark | Application |
|---|---|---|---|
| Canvas / surface / raised | #E7EDF0 / #FFFFFF / #F7F9FA | #101A23 / #172532 / #213443 | Desktop, document, header or inspector |
| Text / secondary | #1A2533 / #526477 | #F0F5F8 / #AEC1CF | Body and supporting labels |
| Primary / on-primary | #245D86 / #FFFFFF | #A8CBED / #172532 | Main action and source link |
| Secondary / selected surface | #315D61 / #E3EDF5 | #A4D3CB / #293F52 | Secondary actions and selected rows |
| Divider / interactive boundary | #C7D2D9 / #677C8C | #344654 / #8DA3B4 | Quiet separators versus required control edges |
| Focus ring | #155C9F | #9DD4FF | 2px ring, 2px surface-colored offset |
| Success / warning / error / information | #236345 / #805300 / #A52D39 / #245D86 | #91D8AE / #F1C66F / #FFADB5 / #A8CBED | Text plus named state on a plain surface |

Calculated light-on-white ratios are 15.48:1 for body, 6.09:1 for secondary text and 7.04:1 for the primary. Dark secondary on #172532 is 8.41:1. Measure all actual state combinations, including focus on selected rows, before approving tokens. Reserve low-contrast dividers for distinctions that do not convey required information.

## 16. Typography system

Use installed Segoe UI, then system-ui, Arial and sans-serif. Body 16/24 regular, compact controls 14/20 medium, labels 13/18 semibold, captions 12/18 regular. Headings 28/36, 22/30 and 18/26 at weight 600. Limit reading width to about 68 characters; wrap paths at separators and allow full-text inspection. Use 14/21 Consolas, Cascadia Mono or monospace for code, coordinates and optional detailed logs. Source quotations may use 18/28 Georgia with a serif fallback. No font fetch. Test at 200% text size and browser zoom.

## 17. Component library plan

| Family | Elements and behavior | Required states |
|---|---|---|
| Actions | Button, named icon button, menu item and tooltip. Native button semantics, one primary action per decision. Tooltip supplements a permanent accessible name. | Default, hover, focus-visible, pressed, busy, disabled with explanation |
| Fields | Labeled input, textarea, search, native select/dropdown, checkbox/switch. Show validation next to field; support clearing search. | Empty, filled, invalid, readonly, unavailable |
| Navigation | App item, breadcrumb, tabs, context menu and keyboard shortcut hint. Menu actions remain reachable outside a pointer menu. | Current, active descendant, collapsed, focus restored |
| Overlays | Native modal dialog with heading, confirmation variant, nonmodal inspector, toast. Critical actions stay available in a persistent view. | Open, awaiting decision, expired, uncertain, dismissed |
| Feedback | Inline error, retry, empty view, short loading indicator, status with label. Reserve space while loading. | Offline, missing, denied, interrupted, complete |
| Workspace | File row with type and path, selectable citation with version/lines, chat message, scoped composer, task event, before/after approval preview. | Selected, stale, no evidence, cancelling, rejected, changed target |

Build thin React wrappers around native controls and typed domain components. Prefer existing React, TypeScript, CSS, Zustand and browser APIs. Define icon size and stroke centrally. Keep business rules and fetches out of button and dialog primitives.

## 18. Responsive strategy

The same restored Terminal occupied x=364…1084 and y≈91…611 through the resize series. These counts measure visible controls whose DOM rectangles crossed the viewport. They do not measure occlusion between windows. The document width stayed equal to viewport width at all sizes, so clipping did not provide a useful horizontal scrollbar. [Per-size screenshots and measurements](docs/ui-audit/before/index.md).

| Viewport | Current observation | Target behavior |
|---|---|---|
| 1920 × 1080 | 0 outside; central hero and large unused canvas behind fixed window. | Focus main reading column; allow secondary source and adjustable windows. |
| 1536 × 864 | 0 outside; separate taskbar chat and window composer visible. | Labeled rail, one obvious primary composer and optional inspector. |
| 1366 × 768 | 0 outside; window fits; limited spare vertical space for launcher or events. | Compact header and bounded independently scrolling events. |
| 1280 × 720 | 0 outside; screenshot shows window occupying most usable height. | Keep composer/decision footer reachable as content scrolls. |
| 1024 × 768 | 2 outside; titlebar extends 60px past right edge. | Re-clamp bounds. Replace permanent evidence column with drawer unless both panes fit. |
| 768 × 1024 | 5 outside; document and window controls clipped despite available height. | Dock primary surface to work area, collapse rail to a labeled switcher. |
| 390 × 844 | 13 outside; restored composer lies off screen. Fresh Terminal also opens 720px wide. | Single active app, Back navigation, wrap long names, sticky composer above mobile keyboard, full-width approval sheet. |

The native idle Actions dialog stayed centered at all seven sizes. On the 390px screen it occupied 351px with 19.5px side gutters. Escape from a pending rename preserved the original file. A fresh preview and explicit approval applied the rename. The maximized Settings sidebar kept its 136px width at all seven sizes, leaving just 252px for settings content on the phone. Its Save control remained inside the viewport. Launcher labels and task pills use ellipsis. Make the full title available on focus and in the opened view. [Measured dialog and Settings geometry](docs/ui-audit/before/interactions.json)

Use available content width, with 1280/1024/768px as starting breakpoints. Break earlier at increased zoom when minimum readable widths would be violated. On phones, show settings navigation as a labeled section selector, file metadata on a second line and evidence in a detail view. Apply max-height and internal scrolling to dialogs, keeping the focused control visible. Verify browser virtual-keyboard behavior on a physical device during implementation. This audit used desktop Chrome viewport emulation.

## 19. Accessibility requirements

Target WCAG 2.2 AA. Require 4.5:1 for normal text, 3:1 for large text and necessary non-text distinctions, visible non-obscured focus, meaningful labels and logical reading order. Standard pointer targets should be at least 24 × 24 CSS pixels with appropriate spacing; prefer 40–44px on touch. Provide a single-pointer and keyboard alternative to drag. Reflow content at 320 CSS pixels, including 400% zoom on a 1280px viewport. Allow scroll inside details without trapping focus. Support forced colors, high contrast and text expansion.

Native dialog Tab stayed inside and Escape from the idle form closed it and returned focus to Actions. Preserve this. Put initial focus on the heading or safest decision in a pending change; explain that dismissing the preview leaves the request pending. The accepted P07.09 execution contract requires an explicit decision. Most file navigation currently lacks keyboard activation. Give icon controls meaningful accessible names instead of relying on glyphs. Use polite status updates for coarse task transitions and one concise alert for a failed action, without announcing every poll. Existing CSS shortens transition and animation durations under reduced motion. Also disable JS smooth scroll and avoid animated wallpaper. Screen reader and physical touch validation remain implementation acceptance work; this browser audit is not accessibility certification.

## 20. AI assistant redesign

Start in an identifiable saved or temporary conversation. Display title, storage scope, history control, transcript and one multiline composer. Enter sends; Shift+Enter adds a newline. Provide a visible Send button, document scope and cancel for accepted active runs. Show provenance, evidence status and source buttons directly below each applicable answer. Keep historical answers visibly historical. Readiness failure should leave draft editing and history reading available. Temporary mode should state its lifetime before the first send.

## 21. File explorer redesign

Open directly to the authorized workspace listing. Use accessible row actions, breadcrumb, relative path, type and optional metadata. Provide inline preview for supported text and a distinct download action for other files. Show Index selection and Ask about this document only when compatible. Separate filename browsing from indexed content search. Resolve citations through the actual reference and display current path, line bounds and excerpt. When a reference is stale, keep the historical answer and explain the failed lookup. No arbitrary OS paths or implied write access.

## 22. Memory management redesign

Always show the owning conversation. List facts and project records with body, provenance, last update, reviewed state and optional expiry. Edit with the current revision, confirm the selected record before delete, and send expiry in the backend's timestamp format. Convert dates in the user's locale, showing the time zone. If the revision changed, fetch the current record and let the user reconcile. Distinguish an empty memory list from a disabled library, a deleted conversation and a service failure. No global memory browser or automatic cross-conversation reuse.

## 23. Task manager redesign

Start with current conversation, paginated runs, status, submission time when available and linked transcript. Select one run for detail. Fetch events after the last displayed sequence in bounded pages. Share one watcher per active displayed run, abort it on scope change, back off on failures and catch up on return. Label actual states including queued, awaiting approval, cancelling, cancelled, interrupted and uncertain. Never derive percent complete from elapsed time. Stop polling after terminal status and event drain. Offer a lookup when a submission result is lost using the original client ID.

## 24. Approval center redesign

Show recoverable pending decisions for known runs and a scoped audit view. Discovery of every pending action would require an explicitly designed, permission-scoped listing API. Each review includes operation, target, destination if any, consequence, bounded before/after and expiry. A rename shows both names. Announce stale/expired previews. Reject, cancel and approve remain separate intents. On ambiguous transport failure recover state by GET first. Keep receipt out of URLs, logs and persistent storage. Approval for an integration or transfer needs its own exact scope and disclosure.

## 25. Settings redesign

Group by Runtime and model, Permissions, Integrations and Appearance. Capability-gate config administration with the actual profile response; browsing and read-only permission information remain useful in a fixed profile. Distinguish preset suggestions, configured model and actual health. Use a masked replacement credential field when supported. Show validation, dirty state, saved state and the reload response. Protect existing migration flow and distinguish hot-reloadable fields from settings requiring restart. Proposed appearance preferences can be local and nonsensitive.

## 26. Command palette

Use Ctrl+K on Windows, with a visible launcher and Escape to close. Register only available destinations and safe navigation commands. Match local command labels immediately. Scope document search separately and debounce the query. Arrow keys move selection, Enter opens the destination, and closing restores focus. “Review pending change” opens the review. A palette shortcut cannot apply a write, enable a connector or send a document.

## 27. Authentication and onboarding

Retain real local pairing, trusted origin, memory-only bearer and no-store requests. Explain where the local code appears. Clear the code on submit, provide retry with an inline error, and cancel outstanding reads on session replacement. After pairing, identify workspace scope from safe available metadata, show model readiness and lead into a useful task. Root selection happens when launching the server. Pending authorization or missing capability gets a truthful explanation. Returning tabs re-pair and restore by reading current server state.

## 28. Notification system

Use inline status beside the triggering control for ordinary saves and index results. Use a single polite live region for completed background tasks, linked to their retained status. Keep approval deadlines, interrupted tasks and unknown outcomes in persistent task detail. Announce a transition once by run ID and status; suppress duplicate poll notifications. Redact document bodies, private paths and credentials from shell-level notices. Clear transient notices when the session changes.

## 29. Error, loading and empty states

| Condition | Surface and action |
|---|---|
| Pairing expired or rejected | Pairing screen, focused code input, server-terminal guidance; retain no bearer or secret in storage. |
| Waiting or unavailable model | Inline readiness and task state, draft remains accessible, cancel only where the run contract supports it. |
| Empty workspace, empty index or empty memory | Explain each scope. Offer browse, index selected document, or add a fact as appropriate. |
| Denied path, stale citation, no supporting evidence | Show which operation could not be verified. Retain historical answer and separate current evidence from previous claims. |
| Uncertain completion or stale preview | Show last confirmed state, offer status refresh. New preview required for a changed target. |
| Failed save, concurrent revision or deleted item | Keep editable draft in memory. Reload current record, reconcile or return to list. |
| Lazy component load failure | Per-app recovery surface with Retry and Close; keep other views usable. Loading fallback must have an accessible name. |

## 30. Frontend architecture

React, TypeScript, Vite and Zustand are adequate. App.tsx already gates pairing and resets session-dependent state. api.ts enforces same origin, refuses redirects, attaches the in-memory bearer and checks which session produced a 401. Keep this as the transport for all protected calls. Add typed response/error parsing for JSON, empty 204s and downloads. Feature modules currently repeat request parsing and status handling. There is no client-side URL router; window identity is the navigation model. Avoid introducing routing or a query framework until navigation demands it.

| Area | Finding and action |
|---|---|
| Shell / state | WindowManager renders stored windows. Window and Taskbar have broad store subscriptions; max z-order is recomputed per pill. Derive the active window once, subscribe by ID, isolate clock ticks. Confirm with React profiler during implementation. |
| Assistant / history | ChatBar has its own portal, position, transcript and busy state. Terminal/SavedRuns own additional composers and status. Extract scoped conversation/run controllers; preserve differing temporary and durable semantics. |
| Events | SavedRuns already aborts reads and clears its timer on effect teardown. Its 250ms loop fetches status and then events, accumulating event rows. Single watcher, bounded event rendering and visible/hidden polling policy reduce work. Preserve cursor and identity recovery. |
| Files | Desktop and FileViewer duplicate file-type dispatch. All three branches of the FileViewer load effect call loadPath. Metadata then read is necessary for some cases. Add stale-response protection and reuse a typed file classification; remove redundant branches after tests. |
| Config | Global config store contains editable settings, app-local section and time-limited save/reload notices have another lifetime. Treat saved, edited and applied values separately. Cancel timers on teardown. |
| Styles / errors | Large single stylesheet contains successive overrides, fixed sizes and multiple text treatments. CSS family names include fonts with local fallbacks. Suspense provides a lazy-app loading fallback. A per-app render error boundary is missing. Inventory obsolete selectors before retiring them. |
| Hardcoded presentation | Terminal's initial welcome claims a connected kernel at localhost:8000 even on the built origin. Derive readiness from health. Desktop includes a .txt2 icon entry outside its recognized preview extension set. Consolidate the two file dispatch tables and test supported extensions before retiring stale entries. |
| Frontend tests | Existing opt-in Chrome/API flows in llm-os/tests/smoke/phase2.py and phase verification scripts cover pairing and workflows. Add targeted focus, viewport, error recovery and visual checks using the existing harness. |

Proposed folder structure within os_frontend/src:

~~~text
app/           AppShell, session lifecycle, navigation and error boundaries
api/           transport, public types, conversations, runs, documents, settings, actions
ui/            reusable controls, dialog, status, focus utilities
shell/         navigation, windows, command registry and notification presentation
features/      assistant, files, memory, tasks, approvals and settings
stores/        window geometry, active scope and nonsensitive preferences
styles/        tokens, base, layout and component rules
~~~

Migrate one vertical workflow at a time. Keep existing process startup, origins, endpoint paths and data contracts. Keep credentials, file contents and drafts out of persisted UI preferences.

## 31. Performance strategy

Single built-frontend sample on this Windows laptop, installed Chrome, fresh isolated browser context, loopback backend and no inference. The measurement includes Playwright request routing and local automation overhead. Use it as a reproducible starting point, not a percentile or a model-speed result. [Measurements](docs/ui-audit/before/observations.json).

| Measurement | Observed | Proposed guardrail |
|---|---|---|
| Main JS / CSS | 219,924 / 34,331 bytes raw, 69,381 / 7,217 bytes independently gzipped | Initial JS ≤85 KiB gzipped and CSS ≤12 KiB. Lazy-load specialist views. |
| Lazy JS | Files 3,527 bytes, Settings 5,647, Terminal 8,649 raw | Record route deltas per change; avoid a global editor, graphics runtime or icon pack. |
| Initial pairing page | DOMContentLoaded 50.9ms, first paint 52ms, first contentful paint 104ms; two Resource Timing entries at sample | Report median and p95 over 20 cold launches in P07.14. Investigate median FCP >250ms on reference hardware. |
| Paired production session through opening Terminal | 9 requests: document 1, scripts 2, stylesheet 1, fetches 4, image 1. All same origin. 0 uncaught page errors, 1 console error; wallpaper 401 independently reproduced. | No unexpected failed assets, external requests or uncaught errors. Explicitly classify expected negative test responses. |
| Idle desktop | Over 5.02s, 19.9ms renderer main-thread task time (~0.40% of interval), 3.35 MiB used JS heap, 165 DOM nodes | Measure at 60s and after 10 open/close cycles. Aim for <1% idle main-thread occupancy and a stable post-cycle heap. |
| Open Terminal | 659ms scripted launcher click → app click → composer visible, including actionability waits and lazy load | Measure direct interaction-to-paint separately; target p95 <100ms for local selection and <500ms to warm app-ready. |
| Component work | Source shows a 1s clock, 15s health interval, run status plus events every 250ms while active. React commit counts, OS process CPU/RSS, GPU and assistive-device latency were not measured. | Profile 10 windows and one long run; inactive views should not re-render on every clock tick. Track heap separately from total browser memory. |

Coalesce health reads and apply visibility-aware polling without losing terminal events. Paginate transcript, memory and file results before adding virtualization. Prefer CSS layout, static wallpaper and local fonts. Avoid permanent blur layers over large surfaces. Re-test with a model consuming memory only under a separately authorized qualification.

## 32. Backend API integration map

| Feature | Existing routes | Integration boundary |
|---|---|---|
| Session / availability | POST /session, GET /health | In-memory session, safe readiness display, real 401 recovery. |
| Files | GET /workspace/files, GET /workspace/files/read with optional download | Relative authorized paths; preserve byte limits, permissions and safe blob download. |
| History | GET/POST /library/conversations; GET/PATCH/DELETE /library/conversations/{cid}; GET messages and export below the conversation | Page records; ask before destructive changes; scope selection to this workspace. |
| Assistant | POST /execute (temporary); POST /conversations/{cid}/runs (durable); synchronous saved turns also exist under /library/conversations/{cid}/turns | Reuse stable client ID for uncertain submit. Use durable contract for the task-visible workflow. |
| Run recovery | GET /conversations/{cid}/runs, GET /runs/{rid}, GET /runs/{rid}/events, POST /runs/{rid}/cancel | Use client_id lookup, after cursor and bounded limit. Polling is the available transport. |
| Memory | GET/POST /library/conversations/{cid}/memory; PATCH/DELETE /library/conversations/{cid}/memory/{mid}; POST /library/conversations/{cid}/consolidate | Correct with revision and optional expiry. Do not imply consolidation runs merely by opening the panel. |
| Documents | POST/DELETE /library/documents/index, POST /library/documents/search, GET /library/documents/citation?reference=… | Display response path/version/line range. Missing references and stale evidence stay visible. |
| Approval / audit | POST /actions, GET /runs/{rid}/approval, POST /actions/{rid}/{approve,reject,cancel}, GET /audit | Pass bound approval receipt. Visibility and actions depend on runtime profile. Recover known runs without implicit mutation. |
| Configuration | GET/PUT /config, POST /config/reload | Available only with appropriate configured profile. Present effective settings and redacted credential state. |

Gaps that need a separate contract decision include changing the authorized root at runtime, globally listing all jobs or outstanding approvals and enumerating installed provider models. Proposed Phase 7 views can use startup scope, conversation-scoped runs and known pending items without expanding permissions.

## 33. Browser testing strategy

Reuse the Windows Vite proxy for development and the built frontend mounted with the API for release checks. Use a new temporary profile, real pairing and disposable workspace for each test. Seed files, a deterministic delayed fixture and a saved conversation. Use semantic selectors, then verify backend state for effects. Test both valid and unavailable configuration profiles and the separate rehearsal profile. Exercise click, Enter, Shift+Enter, Escape, Tab, Shift+Tab, pointer movement and focus return. Test offline, expired session, duplicate submission, delayed/out-of-order reads, stale source, cancellation during progress, rejected preview and lost decision response. Deny off-origin browser requests; do not log codes or bodies. A passing build alone cannot close a UX subdivision.

## 34. Visual regression strategy

Keep the current screenshots as a local diagnostic baseline. After direction selection, capture approved states at 1536×864, 1280×720 and 390×844; check geometry and reachability at all seven sizes. Use the same synthetic copy, pixel ratio, viewport, locale and installed fonts. Wait for real loaded/terminal states. Freeze or mask clocks, expiry times and variable IDs for stable comparisons; redact password fields. Take snapshots of focus, error, loading, empty, overflow, stale source and high-contrast states. Pair a visual diff with a behavior assertion, such as “Open source resolves to the expected excerpt.” A reviewer approves intentional changes; do not blindly regenerate references. Keep personal profiles outside the capture harness.

## 35. Detailed implementation roadmap

At the start of each subdivision, save its original numbered acceptance checklist under `docs/ui-audit/phase-<number>/` and link it here. Keep its original IDs and wording throughout verification. Each numbered subdivision has its own review. The first table defines the work; the second defines the evidence, dependencies and rollback for the same ID. The owner selected Concept C. The first four subdivisions are complete, including the accepted P07.03.1 working baseline. Later rows describe planned work.

| ID · objective | Current problem → proposed design | Components, required APIs and implementation tasks |
|---|---|---|
| P07.01 · Visual audit and planning | Desktop appearance obscures actual capability. Establish an observed baseline and three comparable choices. | Study current shell/apps and mounted APIs. Run real paired workflows with fixtures, inspect geometry, capture both origins, render A/B/C, record findings and update tracker. |
| P07.02 · Design system | Mixed dark/light inheritance and inconsistent controls obscure evidence. Introduce scoped semantic tokens and accessible primitives. | Styles, Button, Field, Dialog, Status, Citation. No new API. Build tokens/typography, focus treatment and state specimens; apply first to a narrowly bounded verified screen. |
| P07.03 · Desktop shell and navigation | Welcome hero and taskbar bury durable work. Put Assistant and real destinations in the chosen shell. | AppShell hosts saved Assistant, Files, Tasks, Approvals, Settings and legacy Desktop tools. Authenticated health supplies readiness and workspace identity. CSS supplies the tonal background. |
| P07.04 · Window management and launcher | Free windows clip, cannot be arranged without a pointer and lose local state on minimize. | Window, WindowManager, windowStore, launcher. No new API. Constrain bounds and restore, manage focus, add keyboard arrangement and a compact stack; distinguish view close from run cancellation. |
| P07.05 · Assistant and conversations | Two temporary inputs and hidden persistence. Unify the entry while preserving explicit conversation scope. | ChatBar, Terminal, SavedRuns, conversation controller. /execute, /library/conversations, messages, durable submit and client lookup. Implement create/select/resume, safe drafts, transcript paging and integrity of retry identity. |
| P07.06 · Files and document intelligence | Retyping paths separates browsing, indexing and evidence. Provide a keyboard-operable Files view and citation inspector. | FileViewer, file-row, search, citation. /workspace/files and read, /library/documents/index, search, citation, saved runs. Carry selection; render status, lines, stale/ambiguous results and safe download. |
| P07.07 · Memory management | Retained records cannot be seen or corrected in the desktop. Add conversation-scoped review. | Memory list, editor, expiry field and deletion dialog. GET/POST memory and PATCH/DELETE item. Implement provenance, time-zone handling, future expiry validation, version conflict and refresh. |
| P07.08 · Tasks and execution events | Only recent run exposed; several components could poll the same run. Add scoped list, detail and shared cursor watcher. | Task list, event items, cancellation, recovery. /conversations/{cid}/runs and /runs/{rid}, events, cancel. Preserve client ID, deduplicate by sequence, suspend hidden polling, recover after reconnect. |
| P07.09 · Permissions and approval center | Actions detached from task context. Present the exact operation before any decision and durable outcome afterward. | Actions, preview dialog, permission summary and audit detail. /actions, /runs/{rid}/approval, decision and audit endpoints. Add scoped recovery, expiry, changed-target handling and explicit consequence. |
| P07.10 · Settings and model configuration | Presets, readiness, save and hot apply are easily confused. Group runtime configuration by capability. | Settings and configStore use GET/PUT /config, POST /config/reload, GET /settings/status, GET /settings/models and GET /permissions. Verified dirty state, read-only profiles, credential replacement, metadata-only inventory and saved-versus-active feedback. |
| P07.11 · Palette and shortcuts | Common destinations require mouse travel. Add searchable local navigation with visible alternatives. | Command registry, palette dialog, keyboard handlers and focus restoration. Reuse navigation and optional scoped document search; no command-specific write API. Add discoverable keys, no destructive execution shortcut. |
| P07.12 · Onboarding and notifications | Pairing ends on an unexplained desktop; transient notices are scattered. Explain trust, scope and actual progress. | Pairing, readiness step, notifications and task links. /session, /health, /workspace/files, run status. Add bounded onboarding, recover on 401, deduplicate notices and avoid secrets. |
| P07.13 · Responsive design and accessibility | Narrow windows and pointer-only paths prevent end-to-end use. Verify every destination with multiple input modes. | Shell, dialog, window bounds, inspector, settings navigation and status. Existing APIs only. Implement reflow/zoom, text wrap, forced colors, reduced motion, keyboard and screen-reader corrections. |
| P07.14 · Complete verification | Independent features can regress together. Qualify the selected direction against user journeys and trust boundaries. | Entire built and development desktop, same paired routes. Run clean fixtures, security/reliability regression, visual comparisons, interaction profiling, packaging and owner review. |

| ID | Tests · visual and functional acceptance | Performance check | Dependency · rollback · status |
|---|---|---|---|
| .01 | Inspect 35 real frames at seven sizes and three matched concepts. Review a real source, cancelled run and rejected edit. Mark missing screens. | Record production startup, requests, heap, CPU proxy and bundle. | Phase 6 checkpoint → remove audit artifacts/revert documentation only → **complete, C selected**. |
| .02 | Computed contrast in both themes, forced colors and focus states. Buttons/fields named, legible and keyboard-operable; no hidden error text. | Compare gzip delta; no remote fonts or runtime UI library. | Owner selection and .01 → revert tokens/primitive adoption as one slice → **complete, ready for visual review**. |
| .03 | Paired first view exposes Assistant/Files/readiness; active destination discernible. Test actual wallpaper load and unchanged denial of protected assets. | Cold shell budget, no off-origin request or recurring decorative work. | .02 → restore prior shell entry → **complete, ready for visual review**. [Verification](PHASE7_DESKTOP_SHELL.md). |
| .04 | Drag/resize, keyboard arrangement, switch/minimize/restore, zoom; visible controls at every width. Draft survives minimize; close returns focus. | Profile moving one of ten windows and hidden view activity. | .03 → revert desktop window management and launcher as one slice → **functionally complete**. [Evidence](docs/ui-audit/phase-7.04/README.md). |
| .05 | New, temporary, saved, switched and restored transcripts. Saved identity visible before submit. Retry lookup yields at most one accepted run. | Bound transcript DOM and initial history fetch; opening history never invokes the model. | .02–.04 → use prior Terminal with same stored records → pending. |
| .06 | Keyboard preview and binary download; search no hits and source stale. Source opens with accurate path, lines and excerpt; denials stay denied. | Bounded search, debounce, cancel stale reads; defer file chunk. | .04–.05 → restore FileViewer and prior explicit indexing → pending. |
| .07 | Scope two conversations; add, correct, expire, delete, refresh and collide revisions. Show provenance, dates and conflict clearly. | Fetch on selected scope only; measure large permitted list and DOM. | .02, .05 → withdraw new view, preserve backend data/contracts → pending. |
| .08 | Replay after lost submit; no duplicate sequence rows, correct final state after cancel and restart. Pending and terminal states distinguishable without color. | One shared watcher per visible active run; stop on terminal, bounded pages. | .05 → return to SavedRuns status polling → [verified](docs/ui-audit/phase-7.08/README.md). |
| .09 | Create/edit/rename rehearsal; approve/reject/expire and close. Show changed target, before/after and outcome. Rejection keeps original bytes. | Load full preview only on review; bounded diff and audit pages where supported. | .04, .08 → return to existing Actions modal → [40 workflows verified](docs/ui-audit/phase-7.09/README.md). |
| .10 | Compare configured/read-only modes, invalid input, concurrent save, reload and protected settings. Model/readiness labels match actual responses. | Lazy module and shared health query; no inference on entry. | .02, .03, .09 → restore earlier settings view/store adapter → [50 workflows verified](docs/ui-audit/phase-7.10/ACCEPTANCE.md). |
| .11 | Keyboard-only open/search/select/close and focus return. Disabled command explains why; no shortcut bypasses a decision. | Local filtering responsive within 100ms; no request per navigation keystroke. | .03–.10 → disable palette registration, retain visible destinations → [50 workflows verified](docs/ui-audit/phase-7.11/ACCEPTANCE.md). |
| .12 | New session, bad code, expiry during an operation, restart and duplicate notices. Workspace scope legible; no stored bearer or unintended replay. | Reuse readiness reads; notification count bounded. | .03, .08–.10 → restore pairing and inline status components → [50 workflows verified](docs/ui-audit/phase-7.12/ACCEPTANCE.md). |
| .13 | Seven sizes plus 320px reflow, 200% text, keyboard, forced colors, reduced motion and Windows screen reader. No unreachable primary action, no focus loss. | Compact mode suspends secondary panes; avoid observer/resize loops. | .02–.12 → roll back failing layout slice; preserve accessible single-pane fallback → browser evidence recorded, Windows reader and physical touch pending. |
| .14 | Seven complete journeys on built and dev desktop. Review images, real status, errors, offline assets, exact security restrictions and regression results. | 20 cold launches, 10 window cycles, long event workload, resource budgets from §31. | .01–.13 and owner review → return to last independently accepted UI slice → [integrated record, secure handover verified](docs/ui-audit/phase-7.14/README.md). |

## 36. Acceptance criteria

P07.01 is complete when every requested screen is either linked to a real frame or identified as unavailable, all seven viewport measurements are recorded, and all three studies render comparably with their limitations identified. The local artifacts meet this gate. The owner selected Concept C and authorized the verified P07.02 foundation.

Phase 7 implementation acceptance requires all seven journeys on the selected design, with accurate evidence, profile-aware controls, observable/cancellable durable work, visible permissions and explicit decisions. Pairing and expiry must preserve the established trust boundary. Keyboard and narrow-screen users must reach the same meaningful actions; contrast and asset loading must pass in the built frontend. Record functional tests, browser captures, performance distributions, remaining exceptions and owner acceptance before closing .14. Live model qualification P04.03 remains mandatory at P10.02 under its original thresholds.

The owner authorized P07.14 before final manual device qualification. Both builds completed the numbered workflows and the additional journey probes. The owner retained the single-owner contract and authorized secure handover as revised Journey G. It passed all 25 checks on both builds. The original simultaneous-owner requirement remains a historical failure. [Traceability and independent review](PHASE7_COMPLETION_REPORT.md)

## 37. Progress tracker

| Milestone | State | Evidence or gate |
|---|---|---|
| Baseline and evidence collection | Complete | Phase 6 commit, real paired Chrome, 28 workflow frames, seven restored sizes, tests of dialog focus, download and fresh mobile geometry. |
| Visual and architecture audit | Complete | Findings F1–F11, measured contrast/geometry and scoped API map. |
| Three studies and recommendation | Complete | Three 1536×864 local renders, comparison and implementation trade-offs. |
| P07.01 audit | Complete | Plan and original roadmap cross-reference. |
| Owner design selection | Complete | Concept C selected. |
| P07.02 design system | Complete, ready for visual review | [Architecture, measurements and rendered evidence](DESIGN_SYSTEM.md). |
| P07.03 desktop shell | Complete, ready for visual review | [Paired workflows, seven sizes, five cold samples and screenshots](PHASE7_DESKTOP_SHELL.md). |
| P07.03.1 external review iteration | Accepted working baseline | [Refined rail, chat, composer, source panel and comparison frames](docs/ui-audit/phase-7.03.1/README.md). |
| P07.04 desktop windows and launcher | Complete | [Lifecycle, geometry, keyboard, session and task continuity checks](docs/ui-audit/phase-7.04/README.md). |
| P07.05 Assistant and conversations | Complete | [30 workflow acceptance crosswalk, tests and functional limits](docs/ui-audit/phase-7.05/README.md). |
| P07.06 Files and document intelligence | Complete | [40 workflows, bounded search, document actions, citation checks and performance](docs/ui-audit/phase-7.06/README.md). |
| P07.07 Memory Manager | Complete | [Scoped editing, retention, explicit links, provenance and performance](docs/ui-audit/phase-7.07/README.md). |
| P07.08 | Verified 45/45 | [Original checklist and evidence](docs/ui-audit/phase-7.08/ACCEPTANCE.md).  Conversation-scoped task history, shared monitoring, cancellation and receipt recovery. [Acceptance report](docs/ui-audit/phase-7.08/README.md). |
| P07.09 | Verified 40/40 | Paired approval history, file preview, single-use decisions, policy overview and linked task navigation. The P07.08 handoff is closed at 45/45. [Acceptance evidence](docs/ui-audit/phase-7.09/README.md). |
| P07.10 | Verified 50/50 | Profile-aware Settings, metadata-only model discovery, protected credentials, workspace staging and revision-checked save/reload. [Evidence](docs/ui-audit/phase-7.10/ACCEPTANCE.md). |
| P07.11 | Verified 50/50 | One typed launcher registry, paired bounded resource search, scoped actions, shortcut help, session-only recents and focus recovery. [Verification](docs/ui-audit/phase-7.11/README.md). |
| P07.12 | Verified 50/50 | [Original checklist and evidence](docs/ui-audit/phase-7.12/ACCEPTANCE.md). |
| P07.13 | Automated gate recorded, manual release checks open | [Acceptance and browser evidence](docs/ui-audit/phase-7.13/README.md). Items 37 and 38 remain partial. Verify spoken task and notification behavior, physical touch, native software keyboard and Windows contrast theme during final manual release qualification. |
| P07.14 | Independently verified | 100/100 numbered, 7/7 current journeys and revised G 25/25 on each build. Seven new cross-feature checks passed in both orders. Owner sign-off remains. [Independent report](PHASE7_INDEPENDENT_REVIEW.md) [Integrated report](PHASE7_COMPLETION_REPORT.md) |
| P04.03 / Phase 10 | Open mandatory release qualification | Offline UI evidence has no bearing on original live thresholds. |

## 38. Remaining decisions and risks

**Current decision.** The owner accepted P07.03.1 and deferred further external cosmetic review until functional implementation is complete. P07.06 completed offline functional verification using the authenticated workspace boundary, existing document index and saved-run service. P07.07 verified conversation-scoped memory and opt-in links. P07.08 verified task management against the durable execution service. P07.09 verified all 40 Approval Center workflows. The original 45 Task Manager workflows are verified and both requirements are closed. [Numbered acceptance evidence](docs/ui-audit/phase-7.08/ACCEPTANCE.md). P07.10 completed its 50 Settings workflows. P07.11 completed its 50 original workflows. P07.12 was authorized and the supplied checklist was saved before production changes. All 50 workflows and the additional master-plan conditions passed. The [functional report](docs/ui-audit/phase-7.12/README.md) records the measurements and limitations. P07.13 was authorized. Its offline engineering and verification record includes the outstanding human checks. P04.03 remains a mandatory Phase 10 release gate. [Optional polish](UI_POLISH_BACKLOG.md) · [Window qualification](docs/ui-audit/phase-7.04/README.md).

**P07.03 baseline.** Review the rendered Assistant workspace beside Concept C, with the inspector open and closed, and the collapsed or mobile navigation at smaller widths. P07.04 subsequently passed its functional gate. [Desktop shell review](PHASE7_DESKTOP_SHELL.md) · [Design system](DESIGN_SYSTEM.md).

Independent review corrected two desktop defects, isolated concurrent Vite fixtures and reproduced the Windows transport-drain stall. The review resolved 13 Phase 7 Ruff findings and classified the 27 inherited findings. [Evidence and remaining debt](PHASE7_INDEPENDENT_REVIEW.md) Phase 8 has a separate performance investigation into 436 ms median cold paint against the 250 ms trigger, rendering and initialization, notification polling, bundle growth and idle resources. [Integrated measurements and release checklist](PHASE7_COMPLETION_REPORT.md)

The largest design risks are presenting a configured model as ready, treating a lost approval response as permission to retry, mistaking historical evidence for a current source, and promising a global queue without a discovery contract. Address these with actual server states and scoped views. Current evidence is from one Windows Chrome setup and synthetic data. The P07.14 workload recorded process memory and sustained latency. The Phase 10 checklist retains P07.13 #37/#38 (partial), physical touch, native software keyboard and Windows contrast themes. [Release checklist](PROJECT_MASTER_PLAN.md) The Phase 6 checkpoint remains the production baseline.
