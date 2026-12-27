# Phase 7.12 acceptance workflows

ONBOARDING

01. First-time user receives appropriate onboarding.
02. Existing user is not repeatedly interrupted.
03. User can skip onboarding.
04. User can resume incomplete onboarding.
05. User can reopen completed onboarding.
06. Onboarding progress survives the documented lifecycle.
07. Backend disconnected state is handled correctly.
08. Pairing-required state is handled correctly.
09. Expired pairing or session is handled safely.
10. Workspace availability is displayed accurately.
11. Missing Ollama installation or connectivity is handled.
12. No installed model state is handled.
13. Installed and active models are distinguished.
14. Model configuration opens the correct Settings section.
15. Read-only and configured profiles are explained correctly.
16. User can continue without an active model.
17. Getting-started actions open the correct applications.
18. Example prompts remain editable before submission.
19. Onboarding completion does not alter permissions.
20. Onboarding does not automatically invoke inference.

NOTIFICATION GENERATION

21. Successful task generates the appropriate notification.
22. Failed task generates a useful error notification.
23. Cancelled task reports its actual terminal state.
24. Pending approval generates an actionable notification.
25. Expired approval is represented accurately.
26. Approval decisions and execution outcomes remain distinct.
27. Backend disconnection generates a bounded notification.
28. Backend recovery updates the relevant state.
29. Model availability changes are handled correctly.
30. Document indexing success and failure are handled.
31. Stale source evidence is communicated accurately.
32. Settings save and reload outcomes are distinguished.

NOTIFICATION CENTER

33. Unread count is accurate.
34. Notification Center opens and closes correctly.
35. Individual notifications can be marked as read.
36. Mark-all-as-read works correctly.
37. Eligible notifications can be dismissed or cleared.
38. Empty notification history is handled correctly.
39. Notification opens the correct originating conversation.
40. Notification opens the correct task or approval.
41. Deleted or unavailable resources are handled safely.
42. Notification actions never execute sensitive operations.

RELIABILITY AND SECURITY

43. Duplicate events do not create duplicate notifications.
44. Refresh and backend reconnection handle events correctly.
45. Multiple tabs do not cause duplicate application effects.
46. Workspace changes and session expiry preserve isolation.
47. Notification content contains no sensitive information.
48. History remains bounded under a large event workload.
49. Keyboard, narrow-screen and 200% zoom workflows pass.
50. Event listeners, timers and subscriptions are cleaned up.

**Result on 28 December 2026: 50/50 passed.** All additional master-plan conditions below passed in the indicated suites.

## Traceability

The table pairs each original workflow with its implementation and verification group. The evidence key below names the corresponding executable tests.

| ID | Original requirement | Implementation | Evidence | Result |
|---|---|---|---|---|
| 01 | First-time user receives appropriate onboarding. | Pairing and guide invitation | Guide | Passed |
| 02 | Existing user is not repeatedly interrupted. | First-use marker and navigation entry | Guide | Passed |
| 03 | User can skip onboarding. | Skip invitation and leave a step | Guide | Passed |
| 04 | User can resume incomplete onboarding. | Browser-local step preference | Guide | Passed |
| 05 | User can reopen completed onboarding. | Completion and explicit reopen | Guide | Passed |
| 06 | Onboarding progress survives the documented lifecycle. | Versioned step preference after refresh and fresh pairing | Guide | Passed |
| 07 | Backend disconnected state is handled correctly. | Pairing transport failure and shell readiness | Pair; Loss | Passed |
| 08 | Pairing-required state is handled correctly. | Memory-only pairing form | Pair; Guide | Passed |
| 09 | Expired pairing or session is handled safely. | Session replacement, 401 teardown, invalid code | Pair; Runs | Passed |
| 10 | Workspace availability is displayed accurately. | Pinned root metadata and unavailable workspace | Guide; Documents | Passed |
| 11 | Missing Ollama installation or connectivity is handled. | Explicit loopback inventory check | Inventory | Passed |
| 12 | No installed model state is handled. | Empty inventory distinguished from lookup failure | Inventory | Passed |
| 13 | Installed and active models are distinguished. | Installed and loaded metadata, configured selection and runtime | Inventory; Settings | Passed |
| 14 | Model configuration opens the correct Settings section. | Existing Settings section target | Guide; Inventory | Passed |
| 15 | Read-only and configured profiles are explained correctly. | Workspace step reflects paired profile | Guide; Inventory | Passed |
| 16 | User can continue without an active model. | Guide and applications remain navigable with no model | Guide | Passed |
| 17 | Getting-started actions open the correct applications. | Existing chat, files, tasks, approvals, memory, palette and settings navigation | Guide | Passed |
| 18 | Example prompts remain editable before submission. | User-controlled saved chat and editable draft | Guide | Passed |
| 19 | Onboarding completion does not alter permissions. | Presentation-only guide progress | Guide; Permissions | Passed |
| 20 | Onboarding does not automatically invoke inference. | No automatic provider request or model load | Guide; Inventory | Passed |
| 21 | Successful task generates the appropriate notification. | Workspace event projection and catalog | Runs; Load | Passed |
| 22 | Failed task generates a useful error notification. | Recorded terminal failure | Runs | Passed |
| 23 | Cancelled task reports its actual terminal state. | Recorded terminal cancellation | Runs | Passed |
| 24 | Pending approval generates an actionable notification. | Owner-bound pending preview | Loss; Decisions | Passed |
| 25 | Expired approval is represented accurately. | Verified expiry reason | Decisions | Passed |
| 26 | Approval decisions and execution outcomes remain distinct. | Separate acceptance, execution, rejection and failure states | Decisions; Loss | Passed |
| 27 | Backend disconnection generates a bounded notification. | Disconnected transition coalescing | Loss | Passed |
| 28 | Backend recovery updates the relevant state. | Recovered health transition | Loss | Passed |
| 29 | Model availability changes are handled correctly. | Health routing and explicit inventory transitions | Inventory | Passed |
| 30 | Document indexing success and failure are handled. | Shared index outcome publisher | Documents | Passed |
| 31 | Stale source evidence is communicated accurately. | Source version validation and outdated index status | Documents; Files | Passed |
| 32 | Settings save and reload outcomes are distinguished. | Save, reload, rejection and staged restart | Inventory; Settings | Passed |
| 33 | Unread count is accurate. | Unread selector, read and unread actions | Runs | Passed |
| 34 | Notification Center opens and closes correctly. | Native center modal | Runs; Zoom | Passed |
| 35 | Individual notifications can be marked as read. | Individual read state | Runs | Passed |
| 36 | Mark-all-as-read works correctly. | Mark all as read | Runs; Load | Passed |
| 37 | Eligible notifications can be dismissed or cleared. | Dismiss and clear read history | Runs; Loss; Load | Passed |
| 38 | Empty notification history is handled correctly. | Session empty state | Runs; Load | Passed |
| 39 | Notification opens the correct originating conversation. | Revalidated originating conversation | Runs | Passed |
| 40 | Notification opens the correct task or approval. | Scoped task lookup and read-only approval preview | Runs; Loss | Passed |
| 41 | Deleted or unavailable resources are handled safely. | Missing task or document recovery | Runs; Documents | Passed |
| 42 | Notification actions never execute sensitive operations. | Navigation without dispatch or approval | Runs; Loss | Passed |
| 43 | Duplicate events do not create duplicate notifications. | Durable sequence and session-local high-water marks | Load; Loss; Decisions | Passed |
| 44 | Refresh and backend reconnection handle events correctly. | Re-pair establishes fresh baseline, reconnect catches up | Runs; Loss; Load | Passed |
| 45 | Multiple tabs do not cause duplicate application effects. | Single-current-owner pairing and view-only navigation | Runs; Assistant | Passed |
| 46 | Workspace changes and session expiry preserve isolation. | 401 clears paired state and workspace revalidation controls access | Runs; Documents; Windows | Passed |
| 47 | Notification content contains no sensitive information. | Fixed catalog; minimal projection and volatile navigation targets | Decisions; Runs; Documents; Loss | Passed |
| 48 | History remains bounded under a large event workload. | 64-row bound across 1,024 delivered events | Load | Passed |
| 49 | Keyboard, narrow-screen and 200% zoom workflows pass. | Keyboard, native 200% zoom and responsive modal bounds | Zoom | Passed |
| 50 | Event listeners, timers and subscriptions are cleaned up. | Abort, unsubscribe, interval and listener cleanup on teardown | Load; Zoom | Passed |

## Evidence key

The production Chrome groups are in [phase712.py](../../../llm-os/tests/smoke/phase712.py).

| Key | Test or suite |
|---|---|
| Guide | `test_guide_and_editable_draft` |
| Pair | `test_pairing_retry_and_expired_code` and `test_session_expires_during_notification_navigation` |
| Runs | `test_runs_links_and_session_privacy` |
| Loss | `test_loss_recovery_and_authority` |
| Inventory | `test_inventory_readiness_and_settings_feedback` |
| Documents | `test_index_outcomes_stale_source_and_missing_workspace` |
| Load | `test_notification_workload` and `test_desktop_measurements` |
| Zoom | `test_keyboard_zoom_and_themes` |
| Decisions | [Paired file and connector projection, expiry and restart API tests](../../../llm-os/tests/test_phase712_notices.py) |
| Settings, Files, Assistant, Permissions, Windows | Existing production Settings, File Explorer, Assistant, Phase 3 permission and desktop window regression suites listed in the [report](README.md) |

## Additional master-plan requirements

The master plans also specify one polite shell announcement, a bounded history, reuse of readiness reads, unavailable capability guidance, bad code and retry, expiry during an operation, restart at the same origin, and no stored bearer or unintended replay. See the Pair, Loss, Load, Runs, Inventory, Windows and Assistant groups. Run detail retains unknown outcomes and deadlines.
