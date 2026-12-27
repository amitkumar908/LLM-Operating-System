# Phase 7.08 · Task Manager and execution monitoring

**27 December 2026 · Functional qualification.** Open **Tasks** from the desktop navigation or launcher, select a saved conversation and choose a run. From Assistant, **Execution details → Monitor this run** opens that exact receipt. The selected run has its own public transcript, submission time, recorded start and finish times where available, and ordered progress events. **Open conversation** returns to the full chat. [Phase 7 acceptance gate](../../../PHASE7_UI_UX_MASTER_PLAN.md#35-detailed-implementation-roadmap).

## Final acceptance

All 45 original workflows passed. The final closeout added oldest-first and newest-first sorting over the full workspace history and explicit minimize and restore controls for Tasks. An explicit Assistant or approval handoff opens the selected receipt even after workspace browsing. Six targeted tests passed in 24.29 seconds on the production build. The 5,000-run first-page read took 10.8 ms in that run. The previous full backend baseline is recorded in the Phase 7.09 report. [Original numbered checklist and test evidence](ACCEPTANCE.md).

## What changed

Previously, the desktop primarily exposed the latest run. Tasks now pages through 20 runs at a time using the conversation sequence. The backend checks the conversation before returning the selected receipt or its transcript. Transcript pages contain up to 40 public messages and use the existing source-access and retention checks.

Assistant and Tasks share one selected-run watcher. It reads event pages of up to 100, resumes from the last seen sequence, ignores repeated sequences, and stops after a terminal run’s event stream is drained. The desktop displays at most 200 events and reports how many were omitted. The active view can refresh a list with other active runs without opening a watcher for each row. Hidden views suspend monitoring. After a transient connection failure, retries back off from half a second to eight seconds.

Recovery uses the original client UUID. Looking up a receipt, switching views and reconnecting only read execution state. An explicit cancellation uses the existing service. If its response is lost, the desktop checks the stored outcome. The changes reuse the existing database schema, execution service, cancellation rules and restart recovery. [Execution architecture](../../../EXECUTION_ARCHITECTURE.md) · [API reference](../../../API_REFERENCE.md).

## Acceptance evidence

The browser tests use the production frontend, Chrome, a paired loopback backend and disposable SQLite workspaces. A deterministic local provider makes submission and cancellation counts observable. Historical edge cases use records written through the repository and a synthetic event stream.

| Workflow | Observed result |
|---|---|
| Open, page and select | Empty and unselected views were usable. A 23-run conversation displayed pages of 20 and three. Keyboard selection, forward navigation, reload and a 360-pixel viewport worked. Separately, an API test interleaved two conversations and admitted another run between page reads. The older page contained the expected IDs without gaps or overlap. |
| Inspect a historical run | An older receipt displayed its own question and answer. The API rejected a conversation mismatch, omitted internal tool output and withheld the saved answer once its source became unavailable. Opening the conversation returned to the correct chat. |
| Resolve a missing acknowledgement | Malformed, unknown and wrong-conversation UUIDs produced distinct results from an accepted UUID. When a real submission response was dropped and a later receipt already existed, recovery selected the originally accepted run. The browser submitted once and the provider ran once. |
| Monitor and cancel | Assistant handed a running request to Tasks. After a disconnect, Tasks resumed monitoring. The browser lost the response to a real cancellation, then displayed the stored cancelled state. There was one cancellation POST and one execution. |
| Suspend and resume | During each 900 ms observation window, the browser made zero selected-run requests while Files was open or while the document was marked hidden. |
| Drain overlapping event pages | A 236-event failed run delivered an overlapping page. The view showed the last 200 sequences once each in order and reported 36 omitted. No further event request occurred during the 850 ms terminal observation window. |
| Distinguish execution states | Stored transitions displayed queued, running, cancelling, awaiting approval, rejected, uncertain and interrupted as text. The uncertain state directed the user to inspect the workspace. Cancellation controls disappeared on terminal outcomes. Completed, failed and cancelled receipts were also exercised. |
| Reopen after interruption | A fresh backend opened the same database. The previously queued receipt appeared as interrupted with the same run ID and exactly one stored run. Recovery did not dispatch it again. |

## Regression checks and reproduction

| Check | Result |
|---|---|
| Backend suite, including two new Task Manager API tests | 485 passed, one existing optional Matrix skip |
| Task Manager browser groups | 6 passed |
| Assistant browser groups | 6 passed |
| Browser and protocol regression tests | 13 passed |
| Process crash and recovery tests | 5 passed |
| Desktop shell workflows | Passed across eight viewport sizes |
| Window-management tests | 7 passed |
| TypeScript and Vite production build, scoped Python lint, Git whitespace | Passed |

In `os_frontend`, run `npm run build` and `npm run test:windows`. From the repository root, use the installed project Python to run `llm-os/tests/smoke/verify_phase3.py` separately with `core`, `tasks`, `assistant`, `browser` and `recovery`. Run `docs/ui-audit/phase-7.03.1/verify.py --workflows-only` for the shell. [Task Manager browser tests](../../../llm-os/tests/smoke/phase708.py) · [API regressions](../../../llm-os/tests/test_phase708_tasks.py).

This report describes the original P07.08 delivery. P07.09 added workspace-wide task browsing, metadata search, execution and conversation filters, recorded token usage and rehearsal approval navigation. [Follow-up qualification and checklist provenance](../phase-7.09/README.md).

The original Tasks view covers durable runs in saved conversations. Temporary chat has no saved receipt; approval decisions remain in the existing Approvals interface. This qualification exercises execution and recovery with synthetic data. P04.03 live-model qualification remains mandatory at Phase 10 under its original thresholds. P07.09 is complete. P07.10 awaits separate authorization.
