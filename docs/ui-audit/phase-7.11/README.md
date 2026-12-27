# Phase 7.11 · Universal command palette

## Using the palette

Click the magnifying glass in the paired desktop header, use **Ctrl + K** on Windows or **⌘ K** on macOS, or use the existing sidebar and desktop launcher buttons. The global shortcut applies outside text editors, select controls and open dialogs. In an editor use the header button. Type a name or alias such as **new chat**, **find files**, **check running tasks**, **model configuration** or **change theme**. Up and Down focus a result, Enter activates it, and Escape returns focus to the opener. Mouse and touch use the same commands.

Choose **Shortcut reference** inside the palette for the available keys. The desktop retains **L** outside editors. In Assistant, **Enter** sends and **Shift + Enter** inserts a line. In Files, the arrows move between rows and **Shift + F10** opens file actions. A focused task button opens with Enter. On a floating title bar, arrows move and Shift + arrows resize. Windows Chrome was exercised on this machine. The Meta binding and macOS label are implemented. Native macOS behavior remains unverified.

## Commands and ownership

| Group | Supported actions |
|---|---|
| Applications | Assistant, Files, Memory, Tasks, Approvals, Settings and Desktop. Existing desktop window identities restore minimized utilities. |
| Conversations | Open the new-chat form, search titles, or open a saved conversation. A selected Assistant conversation exposes rename, export and management through its existing controls. |
| Files | Find filenames or indexed content. Matching filenames show relative paths. Indexed matches open the validated citation. A selected file provides its existing file actions, open and copy-path commands. Eligible indexed documents offer an Assistant draft or summary draft. |
| Tasks and approvals | Show active or completed workspace history, inspect a run, open its conversation, review pending changes and inspect an associated task. Cancellation from the palette requests confirmation. Opening an approval preview retrieves the existing review UI. The owner must make the decision there. |
| Settings | Open AI models, Execution, Credentials, Workspace, Memory and privacy, Integrations, Appearance or Diagnostics. Commands navigate to the existing editor. Saving a change still uses that editor's validation and confirmation. |
| Help and recents | Show the shortcut reference or clear up to five recent built-in command IDs. History lives in the paired shell's memory. Resource identifiers, filenames, queries and record text are excluded from recents. |

The Phase 7.04 launcher already provided a native dialog, indexed window identities, root entries and desktop activation. The sidebar already owned app navigation. Phase 7.11 shares app definitions and a typed command registry across the existing entry points. Mounted views supply contextual actions from their current selection. Activation rechecks the mounted action and resource identity. Pairing loss unmounts the palette, clears recent commands and removes the global key listener.

## Search and ranking

Static commands match locally on each edit. Matching normalizes Unicode compatibility forms, case and spaces. Exact titles rank first, followed by exact aliases, prefixes, word prefixes and substrings. Registry order breaks ties. Results appear in labeled groups. The palette preserves lexical relevance from indexed-document retrieval. Search is lexical and deterministic.

After 180 ms without another edit, the palette sends one authenticated POST with the term in the body. The backend combines the existing pinned file browser, current-citation retrieval, selected-conversation memory pages and workspace task history. A bounded SQLite title lookup uses the current workspace database. Conversation and filename searches prefer exact names and prefixes before cutting the page. Obsolete client requests are aborted and responses are keyed to the term, scope and conversation. Closing stops search.

Each resource group returns up to six hits. An empty palette can list 20 root entries and 20 open windows. Filename traversal follows the existing limit of 64 directories and 2,048 examined entries. Document search covers explicitly indexed documents with current source versions. Memory search covers the selected saved chat and its authorized links. An absent or deleted selection contributes no memory. Open the source application for more results. No search index, database migration or model installation is required.

The API projects labels, relative paths, citation references and scoped record IDs. Task prompts, approval receipts and full document text stay out of search results. Sensitive-pattern queries and labels are suppressed. No query or recent history is written to the configuration file or database. Existing retention rules continue to apply when reading memories. [API contract](../../../API_REFERENCE.md)

## Verification

The [50-row traceability table](ACCEPTANCE.md) maps the original checklist to production browser, registry, API and regression evidence. Tests used synthetic workspaces, disposable Chrome profiles and offline adapters. Native Chrome zoom was changed only in a temporary profile. The palette was exercised at the eight established viewport sizes and at 320×640.

From `os_frontend`, run `npm run build`, `npm run test:commands` and `npm run test:windows`. From the repository root run the installed backend Python with `llm-os/tests/smoke/verify_phase3.py` and each of `palette`, `settings`, `tasks`, `task-checklist`, `approvals`, `memory`, `assistant`, `files`, `browser`, `permissions`, `phase5` and `core`. Both `docs/ui-audit/phase-7.03.1/verify.py --workflows-only` and `docs/ui-audit/phase-7.04/verify.py --workflows-only` exercise the prior desktop. The latter stores captures in its disposable fixture directory.

### Recorded results on 28 December 2026

| Check | Result |
|---|---|
| Original acceptance checklist | 50/50 workflows verified |
| Full offline backend | 507 passed, including the 506 baseline tests. One existing optional Matrix skip. |
| Registry, ranking and Windows window state | 3 registry tests and 7 window tests passed |
| Production browser | 5 palette groups, 4 Settings, 6 Tasks, 6 Task Manager checklist regressions, 4 Approvals, 4 Memory, 6 Assistant, 4 Files and 13 browser/protocol checks passed |
| Permissions and database | 54 permission and 36 Phase 5 database checks passed. These overlap the full backend suite. |
| Desktop | Both shell and window workflow verifiers passed. The window fixture recorded zero external browser requests and zero page errors. |
| Build and analysis | TypeScript, the Vite production build, scoped Ruff, backend-wide critical Ruff and whitespace checks passed |

The final Windows Chrome fixture measured **10.2 ms median** from Ctrl+K to focused search across 12 warm opens. Local registry matching took **0.062 ms at p95** across 300 calls. Typing a command and moving focus to its result took **22.9 ms** including browser automation. A debounced resource search took **220.8 ms** end to end, including the 180 ms delay. Two rapid edits issued one request for the settled term.

After forced garbage collection, sampled JavaScript heap usage changed from 3,810,784 to 4,180,776 bytes over 12 cycles. Total renderer listeners changed from 224 to 225. The document keydown listener count stayed constant across cycles and fell on session expiry. Search traffic stopped while closed. These are single-session measurements with browser instrumentation. They do not establish long-duration memory behavior.

Verification caught a focus regression when reopening after shortcut help. The corrected path resets help state on dismissal and restores input focus. A Task Manager fixture also encountered a missing bundle during a concurrent rebuild. Its complete six-check suite passed against the finished bundle.

## Next phase

P07.12 covers first-time onboarding and notifications. It requires separate owner authorization and its original acceptance checklist saved in the repository before implementation. P04.03 remains a mandatory Phase 10 release qualification under the original live-model thresholds.
