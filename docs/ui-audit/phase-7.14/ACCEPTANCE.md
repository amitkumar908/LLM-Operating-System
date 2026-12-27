# Phase 7.14 integrated acceptance

This record checks the complete path from a desktop action through its authenticated API request to persisted state and visible feedback. A successful notification alone cannot prove a file changed or a run stopped. The integrated fixtures therefore compare Chrome, provider inputs, SQLite records and the real bytes under a temporary workspace. Every numbered item below retains its original wording.

APPLICATION STARTUP AND ONBOARDING

01. Fresh application startup succeeds.
02. Existing installation starts without losing data.
03. Backend health accurately reports readiness.
04. Valid pairing succeeds.
05. Invalid pairing is rejected.
06. Expired sessions require appropriate recovery.
07. Onboarding starts for a new user.
08. Onboarding can be skipped and resumed.
09. Application remains usable without an active model.
10. Backend restart restores authorized application state.

ASSISTANT AND CONVERSATION MANAGEMENT

11. Create a saved conversation.
12. Submit a message and receive a response.
13. Continue an existing conversation.
14. Switch conversations during execution.
15. Restore conversation history after refresh.
16. Rename and search conversations.
17. Export a conversation.
18. Delete a conversation with confirmation.
19. Preserve draft behavior across navigation.
20. Prevent duplicate execution after retry or reconnect.

FILES AND DOCUMENT INTELLIGENCE

21. Navigate nested workspace directories.
22. Search filenames.
23. Search indexed document contents.
24. Preview supported documents.
25. Handle unsupported documents safely.
26. Index and remove a document from the index.
27. Ask questions about a selected document.
28. Generate an extractive document summary.
29. Compare two authorized documents.
30. Open supporting source citations.
31. Verify cited line ranges.
32. Detect changed source documents.
33. Handle deleted source documents.
34. Handle missing information without inventing facts.
35. Report conflicting source evidence correctly.

MEMORY MANAGEMENT

36. Create a saved memory.
37. Link memory to an authorized conversation.
38. Verify memory appears in the intended provider input.
39. Verify unrelated conversations remain isolated.
40. Correct an existing memory.
41. Verify corrected values replace previous values.
42. Expire a saved memory.
43. Forget a memory and verify derived-record cleanup.
44. Export authorized memory records.
45. Verify memory behavior after backend restart.

TASK MANAGEMENT AND EXECUTION

46. Submit and monitor a task.
47. Verify legal execution state transitions.
48. Inspect ordered execution events.
49. Cancel a queued task.
50. Cancel a running task.
51. Refresh during execution.
52. Reconnect from a second authorized browser tab.
53. Recover from a lost submission acknowledgement.
54. Recover from a lost cancellation acknowledgement.
55. Verify matching request IDs prevent duplicate execution.
56. Verify interrupted execution recovery after process exit.
57. Verify bounded admission under concurrent submissions.
58. Verify late responses cannot overwrite cancellation.

APPROVALS AND PERMISSIONS

59. Generate a legitimate approval request.
60. Inspect the complete operation preview.
61. Approve an authorized rehearsal file creation.
62. Approve an authorized rehearsal file edit.
63. Reject an operation and verify unchanged file contents.
64. Reject an expired approval.
65. Reject a stale file preview.
66. Verify concurrent approval attempts cause one effect.
67. Recover from a lost approval acknowledgement.
68. Verify restricted operations remain blocked.
69. Verify real document workspaces remain read-only.
70. Verify pending approvals survive supported navigation.

SETTINGS AND CONFIGURATION

71. Inspect configured and active model information.
72. Validate invalid generation settings.
73. Save a valid configuration.
74. Reload a valid configuration.
75. Preserve the working runtime after reload failure.
76. Detect conflicting configuration edits.
77. Verify write-only synthetic credential rotation.
78. Verify workspace changes take effect as documented.
79. Verify sanitized diagnostic information.
80. Verify configuration recovery after restart.

DESKTOP AND CROSS-FEATURE INTEGRATION

81. Open applications through sidebar navigation.
82. Open applications through the command palette.
83. Restore minimized windows without duplication.
84. Resize, maximize and restore application windows.
85. Open a document from Files in Assistant.
86. Navigate from Assistant to the originating task.
87. Navigate from Tasks to an approval.
88. Navigate from a notification to its correct resource.
89. Verify notification deduplication after reconnect.
90. Verify session expiry clears restricted frontend state.

ACCESSIBILITY AND RESILIENCE

91. Complete primary workflows using the keyboard.
92. Verify narrow-screen layouts across all applications.
93. Verify native browser zoom compatibility.
94. Verify light and dark theme functionality.
95. Verify Hindi, English and mixed-language inputs.
96. Handle backend disconnection during active work.
97. Recover from backend restart without duplicate effects.
98. Handle unavailable resources and malformed responses.
99. Verify application cleanup after repeated workflows.
100. Verify complete application shutdown and fresh restart.

## Verification record

Each row refers to a real run on disposable data. The evidence keys and reproduction commands are in the [verification guide](README.md). Production Chrome used the local API, SQLite and temporary files. The development desktop used the Vite proxy. The seven additional journeys have separate outcomes.

| ID | Requirement | Implementation | Procedure | Expected | Observed | Evidence | Result | Remaining limitation |
|---|---|---|---|---|---|---|---|---|
| 01 | Fresh application startup succeeds. | Shell/lifespan | Open fresh browser and pair. | Usable paired desktop | Guide and Files opened. | A | Pass | Within the recorded fixture scope. |
| 02 | Existing installation starts without losing data. | History/storage | Reopen the fixture DB with a fresh application. | Existing history survives | Same conversation, response and receipt reopened. | A, Storage | Pass | Within the recorded fixture scope. |
| 03 | Backend health accurately reports readiness. | Shell/health | Compare readiness in running, disconnected and malformed states. | Report current capability | Valid snapshot enabled the workspace; malformed HTTP 200 triggered interrupted state. | Health, A | Pass | Within the recorded fixture scope. |
| 04 | Valid pairing succeeds. | Pairing/session | Submit current terminal code. | Paired owner | Connected shell loaded authorized Files. | A | Pass | Within the recorded fixture scope. |
| 05 | Invalid pairing is rejected. | Pairing/session | Submit incorrect code, then edit field. | Rejected code with recovery | Linked error shown; valid retry succeeded. | Onboarding, Accessibility | Pass | Within the recorded fixture scope. |
| 06 | Expired sessions require appropriate recovery. | LocalAdmission/AppShell | Expire owner then request refresh. | Require re-pair | Protected main and notice center disappeared. | G, Onboarding | Pass | Within the recorded fixture scope. |
| 07 | Onboarding starts for a new user. | WorkspaceGuide | Enter fresh profile and inspect invitation. | New owner offered guide | Guide started at step one. | A, Onboarding | Pass | Within the recorded fixture scope. |
| 08 | Onboarding can be skipped and resumed. | WorkspaceGuide | Skip guide, resume at step two after refresh. | Resume correct step | Step two restored, later completed guide. | Onboarding | Pass | Within the recorded fixture scope. |
| 09 | Application remains usable without an active model. | Shell/FileViewer | Start without provider, open folder, request execution. | Browse available; execution unavailable | Synthetic file opened and execution returned 503. | Browser | Pass | Within the recorded fixture scope. |
| 10 | Backend restart restores authorized application state. | History/lifespan | Restart at the same origin; re-pair. | Retain authorized data | Selected conversation reopened; old session no longer valid. | A, F | Pass | Within the recorded fixture scope. |
| 11 | Create a saved conversation. | useLibrary | Create First visit through New chat. | New stable ID | Selector and DB referenced the new ID. | A | Pass | Within the recorded fixture scope. |
| 12 | Submit a message and receive a response. | SavedRuns/RunService | Send a fixture message. | One response | Stored response and one provider call. | A | Pass | Deterministic provider. |
| 13 | Continue an existing conversation. | SavedRuns/History | Submit first, second and post-restart messages to one ID. | Continuity | Reopened conversation held three runs. | Browser | Pass | Within the recorded fixture scope. |
| 14 | Switch conversations during execution. | SavedRuns | Switch away during a held request, then back. | Correct conversation/run | Original selection still displayed running; other chat stayed editable. | Assistant | Pass | Within the recorded fixture scope. |
| 15 | Restore conversation history after refresh. | useLibrary/History | Refresh or restart; pair again. | Restore saved history | Saved answer and selected ID verified. | A, Browser | Pass | Within the recorded fixture scope. |
| 16 | Rename and search conversations. | ConversationManager | Rename, then search case-insensitively. | Filter by saved title | Renamed heading and one matching result. | Assistant | Pass | Within the recorded fixture scope. |
| 17 | Export a conversation. | ConversationManager/library | Export transcript and parse downloaded JSON. | Authorized user and assistant turns | Downloaded synthetic contents matched exact expected archive. | Assistant | Pass | Within the recorded fixture scope. |
| 18 | Delete a conversation with confirmation. | ConversationManager/History | Cancel deletion first, then confirm. | Delete only after confirmation | Record survived Back and disappeared after confirm. | Assistant | Pass | Within the recorded fixture scope. |
| 19 | Preserve draft behavior across navigation. | Conversation library drafts | Switch chats with edited unsent draft. | Draft stays scoped | Switching back restored text; browser storage excluded draft. | Assistant, Onboarding | Pass | Within the recorded fixture scope. |
| 20 | Prevent duplicate execution after retry or reconnect. | RunService/run_store | Lose acknowledgement or restart; look up original key. | At most one execution | Reopened receipt and provider-call count matched one. | Browser, Crash | Pass | Within the recorded fixture scope. |
| 21 | Navigate nested workspace directories. | FileViewer/workspace | Open folder and nested directory via keyboard. | Correct relative listing | Nested Unicode filename opened. | Files | Pass | Within the recorded fixture scope. |
| 22 | Search filenames. | FileViewer/workspace | Search whole workspace for plan.md. | Matching authorized entries | Three fixture documents returned. | Files | Pass | Within the recorded fixture scope. |
| 23 | Search indexed document contents. | FileViewer/retrieval | Index and search Atlas audit. | Indexed hits | Three distinct documents found in Files suite. | B, Files | Pass | Within the recorded fixture scope. |
| 24 | Preview supported documents. | FilePreview/workspace | Open Markdown, search within file, inspect cited lines. | Correct content and lines | Real bytes and 400-line bounded preview verified. | B, Files | Pass | Within the recorded fixture scope. |
| 25 | Handle unsupported documents safely. | FilePreview/workspace | Select a binary fixture. | No rendered text preview | File information and unsupported-format message shown. | Files | Pass | Within the recorded fixture scope. |
| 26 | Index and remove a document from the index. | FileViewer/retrieval | Index a file and explicitly remove it. | Remove only indexed copy | Entry left index and filesystem bytes remained. | B, Files | Pass | Within the recorded fixture scope. |
| 27 | Ask questions about a selected document. | SavedRuns/continuity | Select file in Files; ask deadline question. | Scoped factual answer | Returned Friday with citation to selected file. | B | Pass | Within the recorded fixture scope. |
| 28 | Generate an extractive document summary. | FileViewer/grounding | Prepare summary then explicitly submit. | Extractive overview | Server request used overview and response identified extractive summary. | Files | Pass | Within the recorded fixture scope. |
| 29 | Compare two authorized documents. | Grounding/retrieval | Select West and East for comparison. | Only selected evidence | Both files cited; unrelated Sunday excluded from provider input. | Files | Pass | Within the recorded fixture scope. |
| 30 | Open supporting source citations. | Citations/EvidencePanel | Activate citation then Open document. | Current excerpt and original | Correct content shown in both places. | B | Pass | Within the recorded fixture scope. |
| 31 | Verify cited line ranges. | FilePreview/retrieval | Inspect cited line highlights. | Passage corresponds to source | Final cited line contained the fixture fact. | B, Files | Pass | Within the recorded fixture scope. |
| 32 | Detect changed source documents. | Retrieval/version check | Change source bytes after inspection; open prior reference. | Stale source refused | Alert shown and old line highlight absent. | B | Pass | Within the recorded fixture scope. |
| 33 | Handle deleted source documents. | Retrieval/FileViewer | Delete indexed source or visible file externally. | Missing evidence handled | Deleted file failed current inspection and UI reported unavailable. | Storage, Files | Pass | Within the recorded fixture scope. |
| 34 | Handle missing information without inventing facts. | Grounding assessor | Ask an unanswerable fixture question. | Insufficient-evidence assessment | UI reported insufficient evidence for the unrelated question. | Assistant, Ground | Pass | Within the recorded fixture scope. |
| 35 | Report conflicting source evidence correctly. | Grounding assessor | Ask against incompatible deadlines. | Conflict surfaced | Sources disagree and two independently inspectable citations. | Assistant, Files | Pass | Within the recorded fixture scope. |
| 36 | Create a saved memory. | MemoryManager/History | Create reviewed owner fact from Memory. | Canonical saved fact | Details displayed amber. | C | Pass | Within the recorded fixture scope. |
| 37 | Link memory to an authorized conversation. | MemoryManager/memory_link | Select saved destination, authorize link. | Destination receives canonical memory | Selected owner and linked ID remained distinct. | C | Pass | Within the recorded fixture scope. |
| 38 | Verify memory appears in the intended provider input. | Continuity/context | Ask matching question; capture actual provider input. | Selected fact present | Historical context contained amber. | C | Pass | Within the recorded fixture scope. |
| 39 | Verify unrelated conversations remain isolated. | Continuity/context | Ask from destination before linking. | No cross-conversation context | Recorded memory-context list was empty. | C | Pass | Within the recorded fixture scope. |
| 40 | Correct an existing memory. | MemoryManager | Edit owner record and save. | New revision | Revision 2 recorded. | C | Pass | Within the recorded fixture scope. |
| 41 | Verify corrected values replace previous values. | Continuity/storage | Ask destination again after correction. | Latest value only | Provider context included indigo and excluded amber. | C | Pass | Within the recorded fixture scope. |
| 42 | Expire a saved memory. | MemoryManager/History | Choose Expire now and explicitly confirm. | Expired fact removed | Saved-memory list became empty. | Memory | Pass | Within the recorded fixture scope. |
| 43 | Forget a memory and verify derived-record cleanup. | History/invalidation | Forget canonical memory and read dependent material. | Retire linked and derived records | Linked context absent after restart; storage tests checked invalidation. | C, Storage | Pass | Within the recorded fixture scope. |
| 44 | Export authorized memory records. | MemoryManager/library | Export its conversation memories and parse JSON. | Only authorized visible records | One corrected synthetic record in scoped export. | Memory | Pass | Within the recorded fixture scope. |
| 45 | Verify memory behavior after backend restart. | History/continuity | Restart with same scoped DB. | Retained records persist; forgotten records stay absent | New provider call on restarted app excluded removed fact. | C, Storage | Pass | Within the recorded fixture scope. |
| 46 | Submit and monitor a task. | SavedRuns/TaskManager | Submit held request; open Tasks. | Durable receipt and progress | Matched running receipt after minimizing and opening Files. | E, Tasks | Pass | Within the recorded fixture scope. |
| 47 | Verify legal execution state transitions. | RunService/run_store | Exercise transition matrix and recovery transaction. | Only legal transitions commit | Invalid transitions refused, recovery preserved terminal state. | Execution | Pass | Within the recorded fixture scope. |
| 48 | Inspect ordered execution events. | Run events/TaskManager | Inspect cursor pages and ordered task history. | Ordered, bounded events | Progress cursor advanced with stable ordering. | Tasks, TaskList | Pass | Within the recorded fixture scope. |
| 49 | Cancel a queued task. | RunService/cancel | Fill admission slots; cancel queued jobs. | No later execution | 72 queued cancellations in 384-run workload. | Execution, Load | Pass | Within the recorded fixture scope. |
| 50 | Cancel a running task. | RunService/cancel | Cancel active held provider request. | Terminal cancellation | UI and stored run both cancelled. | E, Tasks | Pass | Within the recorded fixture scope. |
| 51 | Refresh during execution. | SavedRuns/Tasks | Refresh while held, pair, inspect receipt. | Reattach without resubmit | One provider call across refresh and cancellation. | E | Pass | Within the recorded fixture scope. |
| 52 | Reconnect from a second authorized browser tab. | LocalAdmission/History | Pair second tab and select existing conversation. | Supported authorized handoff | Second tab read same receipt and first tab returned to pairing. | G, TaskList | Pass | Second pairing replaces the original owner. [Revised G05–G19](JOURNEY_G_REVIEW.md). |
| 53 | Recover from a lost submission acknowledgement. | SavedRuns/idempotency | Drop real submit reply; recover original key. | Read existing work | Receipt recovered before next deliberate submission. | Browser, Tasks | Pass | Within the recorded fixture scope. |
| 54 | Recover from a lost cancellation acknowledgement. | TaskManager/cancel | Drop cancellation reply after dispatch. | Resolve recorded result | One cancellation POST and terminal cancelled state. | Tasks | Pass | Within the recorded fixture scope. |
| 55 | Verify matching request IDs prevent duplicate execution. | Run repository | Submit concurrent identical UUID and payload. | Same run identity | Two successful responses referenced one ID. | G, Load | Pass | Within the recorded fixture scope. |
| 56 | Verify interrupted execution recovery after process exit. | Lifecycle/recovery | Exit child after admission, provider or delivery; restart. | Recover by stage without replay | Interrupted or completed receipt and at most one provider call. | Crash | Pass | Within the recorded fixture scope. |
| 57 | Verify bounded admission under concurrent submissions. | Bounded admission | Offer 17 submissions per stalled batch. | Sixteen admitted; excess rejected | 384 admitted; 24 capacity refusals. | Load | Pass | Within the recorded fixture scope. |
| 58 | Verify late responses cannot overwrite cancellation. | Run service/terminal guard | Release late provider after cancel. | Cancellation wins | Stored terminal state and response remained protected. | Execution | Pass | Within the recorded fixture scope. |
| 59 | Generate a legitimate approval request. | Actions/file_runs | Request an edit on disposable rehearsal file. | Pending decision | Owner preview appeared before bytes changed. | D | Pass | Within the recorded fixture scope. |
| 60 | Inspect the complete operation preview. | Actions/preview | Read entire before/after and consequence. | Inspectable operation | Synthetic payload and unchanged pre-decision bytes verified. | D, Approvals | Pass | Within the recorded fixture scope. |
| 61 | Approve an authorized rehearsal file creation. | Actions/rehearsal | Approve creation of browser.txt. | Exact resulting bytes | Created synthetic file read back from disk. | Browser | Pass | Within the recorded fixture scope. |
| 62 | Approve an authorized rehearsal file edit. | Actions/file intent | Approve newly previewed edit. | One applied edit | Bytes matched accepted text; one completed receipt. | D | Pass | Within the recorded fixture scope. |
| 63 | Reject an operation and verify unchanged file contents. | Actions/rejection | Reject first edit. | Original bytes | File remained old. | D | Pass | Within the recorded fixture scope. |
| 64 | Reject an expired approval. | Approval expiry | Expire a valid fixture preview before decision. | Stale authority denied | Expired decision produced no file effect. | Permissions | Pass | Within the recorded fixture scope. |
| 65 | Reject a stale file preview. | Actions/file version | Change file after preview then attempt approval. | Re-preview required | New base remained intact; stale decision rejected. | Approvals | Pass | Within the recorded fixture scope. |
| 66 | Verify concurrent approval attempts cause one effect. | Actions/single use | Race decisions for same preview. | At most one effect | Only one decision could consume the approval. | Permissions, Execution | Pass | Within the recorded fixture scope. |
| 67 | Recover from a lost approval acknowledgement. | Actions/idempotency | Drop approved response after server effect. | Reconcile receipt | One request, correct bytes and completed status. | Approvals | Pass | Within the recorded fixture scope. |
| 68 | Verify restricted operations remain blocked. | LocalAdmission/policy | Exercise capability decisions on restricted operations. | Deny where policy requires | 54 permission and independent review assertions passed. | Permissions | Pass | Within the recorded fixture scope. |
| 69 | Verify real document workspaces remain read-only. | Workspace boundary | Use normal document profile and inspect edit capabilities. | Read-only document workspace | Actual mutations confined to disposable rehearsal root. | Permissions, Files | Pass | Synthetic workspace with the real read-only policy. |
| 70 | Verify pending approvals survive supported navigation. | Actions/TaskManager | Close preview; navigate to task and back. | Pending until decision | Owning session reopened the same change. | Approvals | Pass | Within the recorded fixture scope. |
| 71 | Inspect configured and active model information. | Settings/model metadata | Inspect saved selection, inventory and active defaults. | Separate installed/loaded/routing states | Synthetic installed model remained reported as unloaded. | Settings, A | Pass | Within the recorded fixture scope. |
| 72 | Validate invalid generation settings. | Settings/config validation | Enter out-of-range temperature and conflicting budgets. | Cannot save invalid values | Save disabled; backend returned validation errors. | Settings | Pass | Within the recorded fixture scope. |
| 73 | Save a valid configuration. | Settings/config loader | Save valid synthetic model selection. | Persist new revision | Reloadable config contained selected model. | A | Pass | Within the recorded fixture scope. |
| 74 | Reload a valid configuration. | Runtime reload | Apply saved change. | Active runtime updates | Active model label changed to fixture selection. | A | Pass | Within the recorded fixture scope. |
| 75 | Preserve the working runtime after reload failure. | Runtime replacement | Reject candidate provider during reload; send next prompt. | Old runtime remains usable | Unchanged provider served next synthetic request. | Config | Pass | Within the recorded fixture scope. |
| 76 | Detect conflicting configuration edits. | Config revision | Use stale revision after another edit. | Conflict and refresh | 409 preserved current config and allowed explicit refresh. | Settings, Config | Pass | Within the recorded fixture scope. |
| 77 | Verify write-only synthetic credential rotation. | Credential replacement | Rotate synthetic credentials through dedicated field. | Write-only readback | Credential presence changed; synthetic strings absent from DOM/browser storage. | Settings, Permissions | Pass | Within the recorded fixture scope. |
| 78 | Verify workspace changes take effect as documented. | Workspace binding | Stage root then hot reload and restart. | Rebind only on restart | Active root remained old until new lifespan. | Settings, Config | Pass | Within the recorded fixture scope. |
| 79 | Verify sanitized diagnostic information. | Diagnostics | Copy diagnostics and parse exact keys. | Sanitized values only | Version/profile/readiness flags present; path and synthetic secret excluded. | Settings | Pass | Within the recorded fixture scope. |
| 80 | Verify configuration recovery after restart. | Config/runtime | Start fresh configured instance from same synthetic file. | Persist saved model | Restarted Settings reported selected active model. | A, Config | Pass | Within the recorded fixture scope. |
| 81 | Open applications through sidebar navigation. | AppShell/navigation | Navigate each named destination. | Correct main landmark | All seven destinations accessible. | Layout, Windows | Pass | Within the recorded fixture scope. |
| 82 | Open applications through the command palette. | ApplicationLauncher | Search apps and workspace resources and activate. | Correct destination or resource | Scoped commands and guarded destinations passed. | Palette | Pass | Within the recorded fixture scope. |
| 83 | Restore minimized windows without duplication. | WindowManager/store | Repeat minimize, reopen and restore. | Stable IDs | Two windows retained their identities and contents. | Windows | Pass | Within the recorded fixture scope. |
| 84 | Resize, maximize and restore application windows. | Window/store | Drag, keyboard resize, maximize and restore. | Prior floating bounds restored | Geometry assertions passed across measured sizes. | Windows | Pass | Within the recorded fixture scope. |
| 85 | Open a document from Files in Assistant. | FileViewer/Assistant | Choose Ask AI for indexed file. | Correct conversation and document | Submitted from Assistant with selected evidence. | B | Pass | Within the recorded fixture scope. |
| 86 | Navigate from Assistant to the originating task. | SavedRuns/TaskManager | Open execution details then Monitor this run. | Originating receipt | Task view contained matching run ID and status. | Tasks | Pass | Within the recorded fixture scope. |
| 87 | Navigate from Tasks to an approval. | TaskManager/Actions | Navigate from linked task to approval. | Owner can inspect same pending change | Right preview and exact proposed bytes restored. | Approvals | Pass | Within the recorded fixture scope. |
| 88 | Navigate from a notification to its correct resource. | NotificationCenter | Open task, conversation or approval from its notification. | Resource revalidated | Relevant resource opened; deleted resource produced recoverable error. | Onboarding | Pass | Within the recorded fixture scope. |
| 89 | Verify notification deduplication after reconnect. | NoticeStore | Refresh and reconnect after duplicate observations. | Single notification per event | No extra rows after re-reading cursor; 64-row retention. | Onboarding | Pass | Within the recorded fixture scope. |
| 90 | Verify session expiry clears restricted frontend state. | AppShell/session | Expire session and force protected refresh. | Protected state cleared | Pairing replaced app and sensitive resource views unmounted. | G, Onboarding | Pass | Within the recorded fixture scope. |
| 91 | Complete primary workflows using the keyboard. | Native controls/Window | Operate nav, dialogs, editors, windows by keyboard. | Focus and explicit decisions preserved | Targeted six tests and shell workflows passed. | Accessibility, Windows | Pass | Human speech and physical input have separate release gates. |
| 92 | Verify narrow-screen layouts across all applications. | Responsive CSS | Visit seven destinations across 14 viewports. | Reach controls without page overflow | All 98 combinations and control-center probes passed. | Layout | Pass | Emulated viewport and pointer. |
| 93 | Verify native browser zoom compatibility. | Browser reflow | Set native zoom at six levels up to 400%. | Essential navigation remains usable | At 400%, all seven apps accessible in 315 CSS pixels. | Accessibility | Pass | Installed Windows Chrome. |
| 94 | Verify light and dark theme functionality. | Theme tokens | Switch light and dark, inspect contrast and controls. | Readable functional controls | Both themes passed sampled automated and token checks. | Layout, Accessibility | Pass | Native Windows contrast theme awaits manual qualification. |
| 95 | Verify Hindi, English and mixed-language inputs. | Composer/IME | Paste mixed Hindi, English, emoji; exercise composition. | Preserve editing and submit intentionally | Multilingual paste, composition guard and bounded submission passed. | Accessibility, Assistant | Pass | Physical software keyboard awaits manual qualification. |
| 96 | Handle backend disconnection during active work. | AppShell/run recovery | Stop live backend during held request. | Show disconnection and recover | Interrupted connection displayed before restart. | F | Pass | Within the recorded fixture scope. |
| 97 | Recover from backend restart without duplicate effects. | History/idempotency | Restart and inspect prior operation. | No duplicate effect | One durable receipt; SQLite integrity and foreign keys clean. | F, Crash | Pass | Within the recorded fixture scope. |
| 98 | Handle unavailable resources and malformed responses. | Health/source recovery | Supply malformed HTTP 200 health/feed and missing file. | Indicate unavailable response and recover | Malformed data rejected; real response restored connectivity. | Health, Files | Pass | Within the recorded fixture scope. |
| 99 | Verify application cleanup after repeated workflows. | React/lifespan | Repeat navigation, window, notice and DB operations. | Bounded listeners, transactions and jobs | See measured workload and post-cycle census. | Load, Stability | Pass | Bounded workload, not an endurance guarantee. |
| 100 | Verify complete application shutdown and fresh restart. | Lifespan/History | Stop application, restart same root and re-pair. | Clean shutdown and restored records | New runtime opened same history and did not replay completed work. | A, F, Crash | Pass | Within the recorded fixture scope. |

## Owner-approved Journey G reconciliation

All 100 original numbered results retain their scope. Item 52 means reconnect from the newly paired tab. The former owner loses authority. The original extra simultaneous-owner journey failed. The replacement secure-handover journey passed on both builds, 25/25 each. [Original wording, evidence and revised results](JOURNEY_G_REVIEW.md)
