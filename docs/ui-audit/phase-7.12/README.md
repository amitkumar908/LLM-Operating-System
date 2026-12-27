# Phase 7.12 · Onboarding and notifications

**Completed 28 December 2026. All 50 supplied workflows and the additional master-plan requirements passed.** The guide helps a new user reach a real workspace task. The center lets the user return to a recorded outcome after leaving its original screen. [Original checklist and per-workflow evidence](ACCEPTANCE.md)

## First use

Start the local desktop server with a selected workspace, open its desktop and enter the current one-use code printed by the server terminal. The pairing form clears the input on submission. After pairing, choose **Start workspace guide**. The invitation can be skipped. **Getting started** in navigation and **Open getting started** in the Notification Center reopen it. The guide has three steps.

1. **Your workspace** shows the paired root's basename, availability and profile. Workspace selection belongs to server startup or the configured Settings editor's staged restart workflow.
2. **Model readiness** explains the distinction between saved settings, runtime routing, installed weights and resident models. **Check Ollama inventory** explicitly reads local metadata. **Inspect AI models** opens the actual model editor. A user can advance even with an empty inventory or a disconnected service.
3. **Try a workflow** opens the saved-chat form, document browser, task monitor, Approval Center, Memory, palette or Settings. Preparing an example fills an editable draft. A new conversation still needs a title and explicit creation. Sending remains a separate action.

The first step names the root selected at launch. Model settings and inventory use the same metadata reader as Settings. The guide and center load their interface code on first open.

The browser stores one versioned guide preference per origin, containing only a step number or the word `done`. The first invitation is recorded when presented. Leaving a step saves the place, finishing records completion and deliberately reopening a completed guide starts at step one. Private browsing or clearing site data can bring back the invitation. If storage is unavailable, the current tab retains progress until reload. Re-pairing authenticates independently of this preference.

## Event lifecycle

```mermaid
flowchart TD
  Run[Run transitions in workspace SQLite] --> Feed[Paired health read with cursor]
  Decision[Session-local connector decisions] --> Feed
  Feed --> Store[Bounded paired-tab notice store]
  Docs[Verified index and citation results] --> Store
  Config[Settings responses and inventory checks] --> Store
  Health[Observed connectivity and routing transitions] --> Store
  Store --> Center[Unread indicator and Notification Center]
  Center --> Check[Revalidate run, conversation, approval or document]
  Check --> Screen[Open existing application view]
```

The existing foreground readiness reader checks every 15 seconds and on network or visibility changes. It coalesces overlapping reads. A bounded projection selects relevant transitions from the workspace event log. A run can complete while its answer is insufficient or conflicting. The completion message invites the user to inspect its answer and evidence. Accepting an approval and successfully publishing a file are separate transitions. Interrupted and uncertain work retains its original Task Manager record.

SQLite sequence numbers identify durable transitions. The server establishes a lower bound for the new pairing. A previously unopened or unavailable lease uses the pairing time. In-memory connector decisions have their own per-pair sequence. Both sequences allow the client to ignore a repeated page, including after the user has dismissed a row. The store publishes each incoming batch once. An acknowledgement received in a superseded paired session belongs to that session's discarded store. Its 64 newest notices are available in the center. A backlog larger than the center can show is truncated to that size. Task and approval modules retain their normal durable records. A refresh that stays paired catches up by cursor. A page reload, backend restart or replacement pairing starts fresh. Browser tabs retain the existing single-current-owner rule.

File indexing, Settings writes and explicit citation inspection already return results to the initiating tab. Those controls publish a small typed event and keep their inline feedback. Confirmed HTTP rejection, an unconfirmed transport outcome, a staged restart and successful reload have distinct messages. Rechecking an unchanged index creates no new completion. The center keeps recent stable identities for repeated stale-evidence checks. An index or configuration change initiated outside this desktop has no desktop-local acknowledgement to show.

## Ownership and failure handling

- Notification text comes from a fixed catalog. Titles, prompts, snippets, raw errors, paths, receipts, tokens and configuration values are excluded from notifications and browser storage. Private navigation targets are held only in paired memory. The ordinary guide can show the paired workspace basename and active model from readiness.
- Task and conversation links re-read the paired task history. Conversations must still exist. Document links check the file metadata. Opening a pending preview uses the owning session. The user must still decide in Approvals. Unavailable resources leave a recoverable message in the center.
- Read, unread, dismiss and clear update only local presentation. A dismissed approval is still available in Approvals until the server resolves it or its authority expires. An unavailable history read leaves the last cursor intact.
- Native dialogs provide keyboard navigation. The header has one polite area for new notices. The existing health effect owns the timer and abort controller. Closing the center aborts an outstanding link lookup. Unmounting the guide or model editor aborts inventory requests. Session expiry unmounts the paired store.

## Changed files

| Area | Repository paths |
|---|---|
| Shell and pairing | `os_frontend/src/App.tsx`, `components/AppShell.tsx`, `components/Pairing.tsx`, `components/shell.css`, `ui/controls.tsx` under the frontend source |
| Guide and center | `os_frontend/src/components/WorkspaceGuide.tsx`, `NotificationCenter.tsx`, `notices.ts`, `useModelInventory.ts`, `indexDocument.ts` |
| Document and settings producers | Frontend `components/Citations.tsx`, `components/apps/FilePreview.tsx`, `FileViewer.tsx`, `SavedRuns.tsx`, `Settings.tsx` and `stores/configStore.ts` |
| Read projection and session lifecycle | `llm-os/nanobot/api/desktop_notices.py`, `execution.py`, `security.py`, `actions.py`, `file_runs.py` |
| Verification | `llm-os/tests/test_phase712_notices.py`, `llm-os/tests/smoke/phase712.py`, `verify_phase3.py` |
| Handoff | Both master plans, design system, API reference, execution architecture, UI polish backlog and this directory |

## Interview questions

**Why use events here?** A task worker already records a transition when it finishes. The desktop can report that recorded outcome even if its original task view was minimized. It does not need to infer success from a spinner disappearing.

**How do idempotency and deduplication differ?** Idempotency protects an operation such as submitting a saved task twice with the same client ID. Deduplication protects presentation. Receiving event 203 twice should yield one notification. Dismissing event 203 does not change the worker's state.

**What owns each kind of state?** SQLite owns the recorded run, the backend owns approval authority, and the paired browser owns the unread badge. Closing a browser discards the badge while leaving the run available for review.

**How does reconnect work?** The tab sends the last sequence it consumed. The service returns newer eligible transitions in event order within the retention limit. Opening another tab and pairing is a different case because it replaces the previous session.

**Why limit notification metadata?** A header can be visible over an unrelated conversation. A fixed message such as “Task failed” communicates status without displaying the prompt. The user opens the validated task to see details.

**How do you detect a leak?** Repeatedly open and close the center, replay a large event stream, collect the browser heap and inspect listener counts. Then expire the session and watch for requests beyond the previous polling period. A larger heap sample alone does not prove a leak.

## Windows verification

From the repository root, use Node 24 on PATH, the installed frontend dependencies and the existing backend virtual environment. The smoke runner constructs disposable application data, a loopback server and a restricted network environment. The native Chrome zoom check uses its own temporary profile.

```powershell
Push-Location os_frontend
npm.cmd run build
npm.cmd run test:commands
npm.cmd run test:windows
Pop-Location
foreach ($suite in 'onboarding','core','palette','settings','approvals','tasks','task-checklist','memory','files','assistant','browser','permissions','phase5','phase6','recovery') {
    .\llm-os\.venv\Scripts\python.exe -I -X utf8 llm-os/tests/smoke/verify_phase3.py $suite
    if ($LASTEXITCODE) { throw "Failed suite $suite" }
}
.\llm-os\.venv\Scripts\python.exe -I -X utf8 docs/ui-audit/phase-7.03.1/verify.py --workflows-only
.\llm-os\.venv\Scripts\python.exe -I -X utf8 docs/ui-audit/phase-7.04/verify.py --workflows-only
git diff --check
```

For a manual walkthrough, use a disposable workspace. Pair, open the guide, skip at the model step, reload and pair again. Resume from navigation. Prepare an example draft, edit it and leave it unsent. Index a synthetic text document, open the notification and verify its file. Dismiss a rehearsal approval notification, then find the still-pending request in Approvals. Opening the preview and rejecting it should leave the test file unchanged.

## Rollback and next gate

Remove the Phase 7.12 integrations listed above selectively, restore the Phase 7.11 shell, and rebuild the frontend. Preserve earlier uncommitted phases when restoring shared files. The health query extension is optional and there is no database migration to reverse. The guide preference is inert without its reader. Phase 7.13 requires separate authorization, its original checklist recorded at implementation start and a verified Phase 7.12 baseline. P04.03 remains mandatory for Phase 10 release at its original thresholds.

## Regression results

| Verification | Result |
|---|---|
| Original acceptance | 20/20 onboarding, 12/12 generation, 10/10 center, 8/8 reliability and security |
| Additional master-plan conditions | Bad code and retry, expiry during an outstanding read, restart and workspace replacement, private session teardown, bounded shared readiness polling and duplicate suppression passed. The shell has one polite notification announcer. |
| Backend | 509 passed, including the previous 507 and two new notification API cases. One existing optional Matrix skip. |
| New production Chrome workflows | 10 groups passed together on the final production assets. Covers empty, full and deleted history, both profiles, real document indexing, rejected reload, repeated outage, replaced pairing, 1,024 transitions, light and dark, reduced motion, keyboard and native 200% Chrome zoom. |
| Existing application regressions | Palette 5, Settings 4, Approvals 4, Tasks 6, original Tasks checklist regression groups 6, Memory 4, Files 4, Assistant 6. All passed. |
| Foundations | Browser/protocol 13, permissions 54, database 36, Phase 6 execution 21 and crash recovery 5 passed. Focused suites overlap backend coverage. |
| Shell and windows | Both existing workflow verifiers passed at eight viewport sizes. Native zoom, pairing loss and same-origin replacement passed. The window verifier recorded zero external browser requests and zero page errors. New dialogs also passed at 320 CSS pixels. |
| Frontend and analysis | TypeScript and production Vite build passed. Three command-registry and seven window-state checks passed. Scoped Ruff, backend-wide critical Ruff rules, Git whitespace checks and separate new-file whitespace and documentation link checks passed. |

One earlier Approval Center run timed out shutting down its Windows loopback fixture. Its full four-group rerun passed. Verification used disposable configurations, synthetic files, local Chrome profiles and deterministic providers. P04.03 remains a separate live qualification.

**Recommended commit message** · `feat: add guided workspace onboarding and session-scoped notifications`

## Measurements on 28 December 2026

The pre-change sample used the existing Phase 7.11 production assets. The final sample used the Phase 7.12 production build on the same Windows machine with a fresh Chrome context, an empty synthetic workspace and the same measurement fixture. Each startup figure is one navigation to the pairing page. Heap and idle measurements begin after pairing and visible readiness. Renderer task duration from Chrome DevTools Protocol is a proxy for main-thread activity. It excludes backend and whole-machine CPU. These two short samples cannot establish a speedup.

| Metric | Phase 7.11 | Phase 7.12 |
|---|---:|---:|
| Entry JavaScript, uncompressed | 232,306 bytes | 241,104 bytes (+8,798, 3.8%) |
| Navigation load completion | 136.0 ms | 132.2 ms |
| Post-pair JavaScript heap after GC | 3,152,480 bytes | 3,266,584 bytes |
| Renderer task time over 16 idle seconds | 10.13 ms | 3.21 ms |
| Requests during the 16-second idle sample | 1 | 1 |

The final Vite build reports 76.71 kB gzip for the entry module. Opening the guide or center lazily loads its view. Natural foreground delivery took **13.98 seconds** for a completion created just after the first readiness interval. This is the trade-off for sharing the existing 15-second poll. Local acknowledgements publish immediately when their operation returns. Hidden tabs defer the readiness read until visible.

The workload wrote 16 batches of 64 synthetic terminal transitions using SQLite's actual status trigger. The browser consumed each batch and sent its advanced cursor. An explicit online refresh took **20.25 ms median** to observe the response and full indicator, including automation. The center took **49.44 ms median** from the automation click to visible dialog over 20 warm, full-history opens. Duplicate refreshes produced zero additional notices. The center retained **64 of 1,024** transitions.

| Renderer sample | JavaScript heap after GC | Total JS event listeners |
|---|---:|---:|
| Before the workload, empty center opened and closed | 3,457,152 bytes | 231 |
| After the workload and 10 open/close cycles | 4,274,560 bytes | 489 |
| After 20 cycles | 4,341,776 bytes | 489 |
| After session expiry | 4,079,836 bytes | 220 |

The global online-listener count stayed constant across the workload and fell on expiry. No application request occurred during the next 15.5 seconds, including a synthetic online signal. These samples verify the retention limit and teardown behavior. They do not establish long-duration process memory use.

## Corrections during verification

- Both Files and Assistant can index documents. They now use one outcome publisher, so both paths distinguish confirmed results from an interrupted acknowledgement.
- An originating conversation created outside the current sidebar snapshot requires a library refresh after its ID is verified. Task and conversation links now reconcile that selection.
- A deleted run leaves the center open with a recoverable message. Testing also caught a fixture trying to mark already-read rows as read again. The corrected check verifies the disabled control, marks one row unread and exercises the bulk action.
- Opening the guide from another modal or a disappearing invitation needs a stable return target. The shell restores focus to the original visible control or the notification indicator.
- The guide and center load on demand. The store suppresses a repeated stale-source observation and allows a new stale observation after successful reindexing. Each observation gets its own row ID so dismissing one leaves the other in history.
- A full-page width check caught 6 pixels of horizontal overflow at 320 CSS pixels while both dialogs themselves already fitted. At compact widths the connection and model indicators now occupy a second header row.
