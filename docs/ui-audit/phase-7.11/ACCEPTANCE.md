# Phase 7.11 acceptance

Original checklist recorded before implementation.

| ID | Requirement | Implementation | Evidence | Status |
|---:|---|---|---|---|
| 1 | Open command palette using Ctrl + K where supported. | AppShell / globalPaletteKey | N, L · Ctrl+K focuses the input in Chrome | Passed |
| 2 | Open command palette from the header. | AppShell header | N, Z · desktop and compact header button | Passed |
| 3 | Close using Escape. | ApplicationLauncher native dialog | N, L · Escape dismisses | Passed |
| 4 | Restore the original keyboard focus. | ApplicationLauncher opener | N, W · header and desktop trigger regain focus | Passed |
| 5 | Navigate results with arrow keys. | ApplicationLauncher keys | N · Down, Down, Up follow visible result order | Passed |
| 6 | Activate results using Enter. | ApplicationLauncher choose | N, Z · Enter activates the focused result | Passed |
| 7 | Activate results using the mouse. | ApplicationLauncher result buttons | R · click a specific file and memory | Passed |
| 8 | Search application names. | registry / ranked | U, N · app titles select built-in destinations | Passed |
| 9 | Search command aliases. | registry aliases | U · eight natural command variants | Passed |
| 10 | Verify exact-match ranking. | score / palette title query | U, A · exact title wins before the result limit | Passed |
| 11 | Verify prefix and partial matching. | ranked / score | U · prefix, word prefix and substring order | Passed |
| 12 | Handle empty search results. | ApplicationLauncher empty state | N, L · no matching results after response | Passed |
| 13 | Open Assistant. | registry / AppShell.navigate | N · open Assistant | Passed |
| 14 | Create a new conversation. | chat.new / existing new-chat form | N · create and verify one saved title | Passed |
| 15 | Search existing conversation titles. | palette-search conversation query | A, N · Unicode title search | Passed |
| 16 | Open a saved conversation. | ChatContext.showConversation | N · open matching saved chat | Passed |
| 17 | Open File Explorer. | Files command / windowStore | R, W · Explorer in shell and floating window | Passed |
| 18 | Search authorized workspace filenames. | palette-search / workspace.browse | A, R · approved filenames and protected-name exclusion | Passed |
| 19 | Search indexed document contents. | retrieval.search / openFile | A, R · current indexed citation opens, stale version omitted | Passed |
| 20 | Open the correct file among duplicate filenames. | workspace.browse / windowStore | R · same basename in North and South, correct content | Passed |
| 21 | Open Memory Manager. | Memory command / AppShell.navigate | R · Memory Manager destination | Passed |
| 22 | Search authorized memory records. | memory_manager.page / Records | A, R · scope, expiry and selected record details | Passed |
| 23 | Open Task Manager. | Tasks command / Terminal | R, W · open task history | Passed |
| 24 | Filter active tasks. | OwnerHistory / history_page | R · select active and completed status filters | Passed |
| 25 | Open a specific task. | ChatContext.openTask | R · inspect existing selected run ID | Passed |
| 26 | Open Approval Center. | Approvals command / Actions | R · open workspace approvals | Passed |
| 27 | Review pending approvals. | history_page / Actions.review | R · filter pending and inspect original preview | Passed |
| 28 | Open Settings. | Settings command / windowStore | N, W · inline and floating settings | Passed |
| 29 | Open AI model configuration. | settingsSections / SettingsTarget | N · model configuration alias opens AI models | Passed |
| 30 | Open workspace configuration. | settingsSections / SettingsTarget | N · Workspace heading | Passed |
| 31 | Open diagnostics. | settingsSections / SettingsTarget | N, Z · Diagnostics destination | Passed |
| 32 | Open the shortcut reference. | shortcuts / help view | N · keyboard shortcuts reference | Passed |
| 33 | Verify supported appearance commands. | Appearance settings command | N · change theme opens Appearance. Settings regression covers persistence | Passed |
| 34 | Restore an existing minimized application. | windowStore.open / activate | R, W · restore minimized file or Assistant | Passed |
| 35 | Prevent duplicate window creation. | windowStore by ID | R, W · reuse same file window | Passed |
| 36 | Prevent duplicate task creation. | selection navigation / RunService | R, C · run identity and count unchanged, draft sends zero model calls | Passed |
| 37 | Verify document-specific commands. | FileViewer scoped commands | R, C · review actions, copy relative path and prepare summary | Passed |
| 38 | Verify conversation-specific commands. | ConversationManager scoped commands | N · rename prefilled, delete review and dismiss | Passed |
| 39 | Verify consequential action confirmations. | TaskManager / Actions / ConversationManager | C, R, N · dismiss cancellation, reject rehearsal change, dismiss delete | Passed |
| 40 | Verify workspace isolation. | paired storage / pinned workspace | A, W · different root and same-origin re-pair omit retired records | Passed |
| 41 | Verify expired authentication handling. | LocalAdmission / apiFetch | A, L · expired bearer returns to pairing | Passed |
| 42 | Verify stale result cancellation. | AbortController / response key | L · delayed obsolete response cannot appear after newer result | Passed |
| 43 | Verify backend disconnection behavior. | ApplicationLauncher retry | L · abort transport, retain local UI, retry successfully | Passed |
| 44 | Verify keyboard shortcut conflict handling. | shortcut guards / native modal | N, C, R, W · text editing, multiline input and approval review | Passed |
| 45 | Verify IME-safe input behavior. | composition guards | L · held composition suppresses search and Enter activation | Passed |
| 46 | Verify narrow-screen interaction. | launcher layout / header | Z · nine viewport sizes, including 320×640 and 360×800 | Passed |
| 47 | Verify 200% browser zoom. | native modal and desktop shell | Z, W · actual 200% Chrome page zoom and result activation | Passed |
| 48 | Verify recent-command behavior where supported. | session-scoped recent IDs | N, L · bounded list, explicit clear, fresh pairing | Passed |
| 49 | Verify cleanup after repeated opening and closing. | paired shell effect / search effect | L · 12 open-close cycles, no closed searches, listener removed on expiry | Passed |
| 50 | Verify zero unintended inference or external requests. | scoped command handlers / paired services | C, L, W · no provider call from document commands, no unintended writes or external browser requests | Passed |

## Evidence key

| ID | Reproducible evidence |
|---|---|
| N | `test_navigation_and_conversation_controls` |
| R | `test_files_memory_tasks_and_approval` |
| C | `test_scoped_commands_preserve_execution_authority` |
| L | `test_lifecycle_keyboard_and_network` |
| Z | `test_viewports_and_native_zoom` |
| A | `test_palette_scope_and_projection` |
| U | Node command registry, alias, ordering, Unicode and local latency tests |
| W | Phase 7.04 production window verifier, including same-origin replacement, minimized-window restoration and native zoom |

[N, R, C, L and Z browser tests](../../../llm-os/tests/smoke/phase711.py) · [A paired API test](../../../llm-os/tests/test_phase711_palette.py) · [U registry tests](../../../os_frontend/tests/commands.test.mjs) · [W window verifier](../phase-7.04/verify.py). [Completion report, scope and measurements](README.md)
