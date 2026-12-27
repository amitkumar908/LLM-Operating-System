# Phase 7.07 · Memory Manager

27 December 2026 · Windows · production React bundle, loopback API, SQLite and isolated synthetic workspaces

All 40 requested acceptance workflows passed across browser and backend checks. The paired owner can manage memory from the sidebar or launcher, review one of their own saved messages before saving it, and explicitly authorize a reviewed record for use in another conversation. The same record supplies both conversations, so a correction or deletion reaches both.

## Audit and implementation

Phase 5 already provided workspace-isolated databases, conversation-owned facts and project notes, provisional summaries, unreviewed legacy imports, revision-checked corrections, consolidation cutoffs, expiry cleanup and conversation export. Indexed documents and source-version receipts had separate lifetimes. The desktop lacked a memory application, scoped pagination, conflict feedback, review from a transcript and a memory-only export.

The new application uses the existing authenticated client, saved-run service, context builder, source inspector, theme controls and desktop navigation. It displays persisted records in 20-row pages. Search uses Unicode case folding. Filters cover category, ownership and scheduled expiry. Sort order uses creation or update time with a stable ID tie-breaker. Record details show the owner, provenance, review state, revision, timestamps and expiry. Minimize and restore preserve the draft in this paired session. A changed pairing clears the view and drafts.

Schema 6 adds an optional subject, a nullable pointer to an originating user message and explicit links between conversations and reviewed memory. An owner-defined subject identifies competing values. A transaction rejects a duplicate value or occupied subject. The application never chooses the winner of a semantic disagreement. Absolute expiry is entered in the user's displayed time zone. A stale edit keeps the proposed value and requires review of the new revision.

The originating turn can show its recorded memory selection count before prompt trimming and any currently authorized document evidence. Stale evidence is labeled when the source changes. Export is a single JSON snapshot of the selected conversation's retained records, including authorized links, even when the user is viewing a filtered page. Deletion confirmation explains the consequences for dependent answers and summaries. Previously exported copies remain independently held.

## Acceptance evidence

| Requested workflows | Observations |
|---|---|
| 1–5 · Open, empty, create, reload, restore | Opened Memory from the sidebar and launcher. Created an owner-reviewed project record, reloaded the production application, paired again and recovered the record from SQLite. |
| 6–9 · Search, category, creation order, update order | Searched Hindi text and filtered by fact/project, linked origin and scheduled expiry. A correction moved an older record to the top of updated order. Created order still put the latest creation first. |
| 10–14 · Edit, cancel, empty, duplicate, conflicting value | Cancel preserved the committed body. Save advanced the revision. Empty input disabled Save. Repeating a value and attempting a different value for the same subject each produced a conflict. |
| 15–20 · Expire, exclude, forget, decline, exclude, restart | Scheduled a future expiry and confirmed immediate expiry. The API test advanced a synthetic expiry and verified removal from both chats and exports. Keep memory cancelled forgetting. Confirming forget removed the record. The fixture provider received neither the old nor corrected value after deletion. Reopening the database preserved deletion. |
| 21–24 · Provenance, authorized source, deleted source, stale document | Reviewed a saved user message, inspected its originating turn and opened its actual citation. Changing the document produced a stale-source state. Opening the source conversation restored its ID. Deleting that chat made the old source unavailable and removed the linked row on refresh. |
| 25–28 · Export, Unicode, workspace and conversation isolation | Parsed the downloaded JSON and compared the Hindi body. Replacing the loopback service at the same origin required new pairing and cleared the old editor. A new chat received no memory until explicitly linked. An unrelated chat remained isolated. |
| 29–32 · Corrected context, forgotten context, consolidation and concurrency | Inspected actual deterministic-provider inputs for an authorized second chat. The old value disappeared on correction, then the corrected value disappeared on forget. The cutoff excluded older turns from consolidation. Re-importing the unchanged legacy fixture after forgetting its memory left the export empty. Two writes at one revision produced one commit and one 409. The browser preserved the stale draft for explicit reconciliation. |
| 33–37 · Disconnect, pagination, minimize, keyboard, narrow layout | Disconnected and refreshed to recover. Displayed 20 then three rows from 23 records. A delayed search could not displace a newer query. Minimize/restore retained unsaved text. Keyboard Enter opened the editor. A 360-pixel viewport supported expiry confirmation without horizontal page overflow. |
| 38–40 · Independent conversations, source documents and credentials | Verified unrelated conversation history survived forgetting and restart. Confirmed the source file retained its fixture contents after memory and conversation operations. Recognizable credential text in either body or subject was rejected and absent from exported JSON. |

[Running-browser tests](../../../llm-os/tests/smoke/phase707.py) · [Paired API and provider-context tests](../../../llm-os/tests/test_phase707_memory.py) · [Existing consolidation, migration and retention checks](../../../llm-os/tests/test_phase5_review.py)

## Performance on this laptop

Each entry is the median of five operations in milliseconds. The first-page, pagination, search, filter and mutation timings include authenticated in-process ASGI handling and SQLite. Context measures the existing saved-turn context builder. These measurements exclude browser transport, rendering and inference. The 10,000-record workload used 100 conversations of 100 records to preserve the existing per-conversation admission limit. Each request acted on one conversation.

| Total records | First page | Later page | Search | Filter | Create | Correct | Forget | Context | Database bytes |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 3.26 | 2.52 | 2.32 | 2.09 | 5.92 | 6.98 | 5.69 | 2.44 | 163,840 |
| 100 | 4.41 | 2.94 | 2.10 | 2.35 | 5.84 | 7.42 | 5.44 | 2.79 | 184,320 |
| 1,000 | 3.53 | 2.47 | 2.02 | 2.75 | 6.06 | 6.80 | 6.13 | 3.26 | 372,736 |
| 10,000 | 3.89 | 2.75 | 2.11 | 2.38 | 6.24 | 7.14 | 5.79 | 2.85 | 2,224,128 |

[Measurement script](measure.py) · [Raw results](performance.json)

## Regression verification and change inventory

| Check | Result |
|---|---|
| Complete backend | 483 passed, one existing optional Matrix skip. Includes schema migration, transaction, consolidation, context, expiry and restart coverage. |
| Dedicated suites | 36/36 Phase 5 database checks, 54/54 permission checks and four Memory Manager browser groups. |
| Existing desktop | 6/6 Assistant browser groups covering 30 workflows, 4/4 Files groups covering 40 workflows, 13/13 browser/protocol regressions, 22/22 shell workflows across eight sizes and 7/7 window tests. |
| Offline AI | 60/60 original, 38/38 and 24/24 independent routing. Historical and source-bound grounding 57/60 and 58/60. Confirmation sets 43/44 and 27/27. |
| Build and static | TypeScript and Vite production build, Ruff on touched Python files, Git whitespace checks and new-file checks passed. |

- **Backend.** `llm-os/nanobot/session/storage.py`, `session/memory_manager.py` and `api/library.py` under the same package.
- **Desktop.** Under `os_frontend/src/components/`, `apps/MemoryManager.tsx`, `apps/SavedRuns.tsx`, `AppShell.tsx`, `ApplicationLauncher.tsx`, `DesktopTools.tsx`, `Taskbar.tsx`, `conversations.ts`, `assistantApi.ts`, `useSavedRun.ts` and `shell.css`.
- **Tests.** Under `llm-os/tests/`, `test_phase707_memory.py`, `smoke/phase707.py`, `smoke/verify_phase3.py`, `test_phase2_contracts.py`, `test_phase5_review.py` and `test_phase61_grounding.py`. Existing route and migration assertions now cover the expanded API and schema version.
- **Documentation.** Both master plans, the memory architecture, database design, API reference, polish backlog and this directory.

Reproduce with the project interpreter and `llm-os/tests/smoke/verify_phase3.py` suites `memory`, `core`, `phase5`, `permissions`, `assistant`, `files` and `browser`. The browser groups require the production frontend build. Run the existing window tests, P07.03.1 shell verifier with `--workflows-only`, frozen evaluation commands and the sampler above. [Frozen evaluation commands](../../../PHASE6_ACCEPTANCE.md#reproduction)

## Limits and next gate

The manager shows retained active records. Expired values are purged on access. Memory selection remains lexical and bounded to four candidates before context trimming. Open-ended text can contain conflicting claims or unrecognizable secrets. The existing conservative retention policy can invalidate additional older derived output in an affected conversation. Ordinary user prompts, independent documents, backups and prior exports have separate lifetimes. Verification measured application behavior with fixtures. P04.03 remains mandatory at P10.02 under the original live-model thresholds.

P07.08 requires separate authorization. Its task list and recovery views can build on the verified conversation identity, run receipts, owner checks and ordered event cursor. Its acceptance must cover cancellation, duplicate-event suppression and reconnection.
