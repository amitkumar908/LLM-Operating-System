# Phase 7.09 · Permissions and Approval Center

**27 December 2026.** The paired Windows desktop integrates the existing permission engine, approval resolver, run events, rehearsal filesystem and bounded audit log. Approval history records the owner's decision separately from what happened on disk. The tests below used temporary workspaces, the production frontend, a synthetic connector and a local in-memory cloud transport.

## Task Manager follow-up

| Requested capability | Evidence |
|---|---|
| Workspace-wide history, pagination and large histories | **Tasks → Browse workspace history** pages saved and rehearsal runs by descending sequence. A synthetic workspace held 5,000 saved runs across two conversations and a separate private one-shot run. The first 20-row authenticated ASGI page took 7.7 ms in the final backend run. Twenty-five filtered 100-row pages returned all 2,500 expected matches exactly once. This is a single local measurement. |
| Search, state, date and conversation filters | The API and desktop support searching run IDs, titles and relative rehearsal targets. Status, time range and conversation filters compose. Exact record links resolve by run ID. The browser selected a filtered task and returned to its conversation. |
| Token usage and approval navigation | Execution details displayed the provider-recorded prompt and completion counts in a synthetic receipt. Missing counts read “Not recorded”. A rehearsal task opens its own Approval Center record. The center opens the corresponding live task. |
| Privacy and retention | Workspace summaries exclude prompt bodies and one-shot API identities. A second workspace returned no rows from the first. Deleting a linked conversation removed the run, its events and approval metadata and prevented use of the outstanding preview. |
| Earlier evidence | The six Task Manager browser groups cover receipt identity, chronological and bounded events, overlapping page delivery, hidden-view suspension, cancellation, lost acknowledgement and restart. [Original task evidence](../phase-7.08/README.md) · [Task Manager browser tests](../../../llm-os/tests/smoke/phase708.py). |

The owner supplied the original numbered checklist. All 45 Task Manager workflows passed, closing the outstanding handoff. The final production build passed six targeted checks, including task sorting, minimized polling, document navigation and the related approval handoff. All 40 P07.09 workflows remain verified. [Original P07.08 checklist and traceability table](../phase-7.08/ACCEPTANCE.md).

## Approval Center acceptance

The numbers correspond to the 40 workflows in the P07.09 authorization. Browser checks establish the desktop interactions. API, SQLite, permission and crash tests establish enforcement and disk effects.

| Workflows | Verified behavior |
|---|---|
| 1–5 · Entry, empty state, pending and detail | Sidebar and launcher opened the center. Empty history, a count of one pending request, explicit review and inspecting the selected record were exercised. Opening and closing review left the file intact. |
| 6–9 · Create, edit, rename and diff | Preview displayed the relative name, rename destination, byte counts, current and proposed content, removed and added lines, and source version where applicable. A 32,768-byte Unicode proposal round-tripped in full. An oversized proposal was refused before approval. The dialog scrolls long text. |
| 10–13 · Decisions and exact disk effects | A confirmed edit changed only the selected rehearsal file to the expected bytes. Create and rename tests compared paths and final bytes. Rejection retained the original file; 21 rejected create requests left an empty directory. |
| 14–16 · Expiry, changed and missing targets | Time expiry removed decision authority. Changed bytes, replacement identity, removal and external rename invalidated the preview. A fresh request showed the actual new base. The API verified disk contents and the durable failed outcome. |
| 17–20 · Competing requests, cancellation and lost acknowledgement | Two competing confirmations for one receipt produced one success and one conflict. Pairing another browser tab invalidated the first session. Cancelling the task removed pending authority. Chrome dropped a successful approval response, read back the completed run and observed one decision POST and one file change. |
| 21–22 · Refresh and restart | Refreshing history in the current session preserved the pending request. A browser reload required re-pairing and invalidated it. Process recovery retained or reconciled execution evidence without restoring authority or repeating publication. |
| 23–27 · Task, conversation, Assistant and Files | An Assistant request linked a rehearsal edit to a saved conversation. Tasks displayed awaiting approval and then completed. Both surfaces opened the same approval. Assistant displayed the latest linked decision and execution outcome. Files showed the resulting file; its rehearsal entry point also passed the existing Files tests. |
| 28–31 · History controls | The browser paged 21 real decisions, searched by relative target, combined decision and operation filters, applied a date limit and selected a matching receipt. Backend tests exercised conversation, exact run and execution filters. |
| 32–35 · Capabilities, isolation, expiry and redaction | The overview queries backend policy for reading, listing, indexing, rehearsal operations, connector activation, cloud transfer, messaging, shell and deletion. Session expiry blocked all protected history reads. Separate workspaces returned separate records. Tests inspected summaries, audit output and rendered text for the synthetic credential and receipt. |
| 36–37 · Keyboard and small screens | Enter opened the launcher result and selected a filtered record. Escape dismissed a preview without deciding it. At 360 pixels, the full dialog fit on screen, a rehearsal create was previewed and rejected, and the selected receipt updated to rejected with no change on disk. |
| 38–39 · Connector activation and document transfer | Chrome approved the synthetic local-status connector and cloud activation separately. Document transmission required its own preview showing the document, destination, model and exact text. The injected transport received a single request only after confirmation. Existing transport checks compared the payload with the reviewed text. |
| 40 · Uncertain outcome | A failed rehearsal publication produced a consumed receipt, a recorded grant and an uncertain execution. No file was created and replay was refused. An interrupted synthetic cloud response displayed an uncertain outcome in the center and the sanitized decision log. |

[Approval Center browser checks](../../../llm-os/tests/smoke/phase709.py) · [History and filesystem checks](../../../llm-os/tests/test_phase709_approvals.py) · [Single-use and permission tests](../../../llm-os/tests/test_phase3_permissions.py) · [Execution and restart tests](../../../llm-os/tests/test_phase6_workflows.py).

## Regression results

| Suite | Result |
|---|---|
| Complete offline backend | 496 passed, one existing optional Matrix skip |
| Approval Center, Task Manager, Assistant | 4, 6 and 6 browser groups passed |
| File Explorer, Memory Manager | 4 browser groups passed in each suite |
| Existing browser and protocol checks | 13 passed |
| Permission and Phase 6 workflow suites | 54 and 21 passed, including competing confirmations, idempotency and cancellation |
| Crash recovery and window management | 5 and 7 passed |
| Desktop shell | Workflow verifier passed across eight viewport sizes |
| TypeScript, Vite production build, scoped Ruff and whitespace checks | Passed |

To reproduce, run `npm run build` and `npm run test:windows` in `os_frontend`. From the repository root run the project Python with `llm-os/tests/smoke/verify_phase3.py` and each of `core`, `permissions`, `phase6`, `recovery`, `approvals`, `tasks`, `assistant`, `files`, `memory` and `browser`. Run `docs/ui-audit/phase-7.03.1/verify.py --workflows-only` for the desktop shell.

## Limits and next gate

- Durable file approval history contains the minimum metadata needed to identify the operation. Proposed text and single-use receipts exist only while a decision is pending. Earlier file records display whatever metadata survived in the original intent and events. A workspace-initiated operation has no originating chat unless explicitly linked.
- Connectors and cloud decisions retain the existing process-local audit history, up to 512 mixed events. They have no durable file-task identity. External delivery uncertainty requires operator review. Real accounts and personal workspaces were outside this qualification.
- File writes remain limited to root-level files in the app-owned rehearsal workspace. Actual personal workspaces remain read-only. Filesystem publication and SQLite cannot commit in a single transaction. The existing intent reconciliation records ambiguous outcomes after interruption.
- P07.10 requires owner authorization for Settings and model configuration work. Preserve profile-aware controls and the distinction between saved settings and an applied runtime configuration. P04.03 remains a mandatory Phase 10 release qualification under the original thresholds.
