# Phase 7.05 · Assistant and conversations

27 December 2026 · Windows · production frontend in installed Chrome · disposable workspaces and deterministic providers

The paired Assistant now manages saved conversations from creation through export and deletion. It uses the existing SQLite store and Phase 6 scheduler. P07.03.1 remains the accepted visual baseline.

## Audit and implementation

| Area | Existing implementation | Phase 7.05 change |
|---|---|---|
| Conversation library | Create, select, recent titles, per-tab selection, authenticated CRUD and export APIs | Search all loaded titles, rename, confirm deletion, and download a historical transcript containing only title and public messages. Retrying a create with its original UUID returns the original conversation. |
| Composer and thread | Multiline input, IME guard, native height adjustment, saved run submission, cancellation and event pages | Keep drafts and document choice in paired-session memory. Restore the latest authorized run independently of tab history. A 40-row backward cursor loads older messages and preserves the reading anchor. A jump control returns to the latest turn. |
| Execution | Durable run states, admission receipts, read-only saved turns, approval controls and primary Assistant window | Keep send disabled during reconciliation. Reconnect by reading state. Recover lost delivery by UUID. A retryable terminal failure can restore its original input for review while the tab retains it. Send then creates a new identity. Progress uses actual ordered backend events. |
| Answers | Plain paragraphs, limited tables and fenced code | Render headings, lists, quotations, inline code and HTTP(S) links as React elements. Code and tables scroll horizontally. Clipboard controls copy the original response or code. HTML remains literal and credential-bearing or unsupported destinations remain text. The established attribution guard can withhold an unverified model link. |
| Documents and sources | Authorized TXT/Markdown indexing, bounded retrieval, versioned citations, EvidencePanel and workspace file preview | Fix the document chip that previously searched every indexed file. Constrain candidates before ranking in both search engines, verify unchanged index selections, distinguish ineligible files, and recheck historical evidence on demand. A bounded follow-up can reuse a single prior subject with current source context. |
| Temporary chat | One-shot compatibility endpoint and transient messages | Reuse the response renderer, guard repeat submissions and stop an accepted temporary run through its receipt. Temporary replies and drafts remain in memory. The legacy floating ChatBar has no entry point in the paired shell. |

## Running-application acceptance

| Requested workflows | Verified behavior |
|---|---|
| 1–7 · Create, send, receive, multiline, Markdown, copy response and code | One saved run and one provider call. Hindi and multiline text survived input, paste and export. Both clipboard actions were read back. Native Windows line endings were normalized for the multiline comparison. Wide code and tables stayed within a 390-pixel viewport. |
| 8–14 · Rename, switch, restore, search, older messages, export, delete | Title search found a different chat, switching restored the unsent draft, and refresh restored the authorized selection. Paging expanded 40 displayed messages to 70 with the reading anchor checked. Export matched the expected public JSON. Back cancelled deletion and confirmation removed the selected record. |
| 15–22 · Index, ask, inspect, copy excerpt, follow up, handle missing information, conflict and changed sources | A missing file produced an indexing failure. A scoped question cited only the selected file despite another indexed deadline. The evidence opened at the actual line and its copied excerpt matched the file. Tests exercised partial and insufficient support, both sides of a disagreement, and invalidation after the file changed. |
| 23–28 · Cancel, minimize, refresh, restart, disconnect and prevent duplicates | A held task remained visible through conversation switches, minimize and refresh after re-pairing. Pairing a second tab replaced the first owner. The newly paired tab inspected the same still-running receipt and cancelled it with zero new submissions. The held provider fixture had not returned during that observation. Offline/online recovery and duplicate form submissions preserved a single provider invocation. The protocol suite also exercised same-origin restart and a lost acceptance response followed by intentional resubmission. |
| 29–30 · Model unavailable and workspace isolation | The shell displayed the unavailable model and disabled saved Send. Same-origin workspace replacement required pairing, rejected the old selection and showed the new workspace's history. An unrelated conversation requested clarification for an unbound follow-up. |

The four-turn project-notes exercise recorded four fresh source reads in the same conversation and rendered a three-point reply. Expiring a dependent memory removed its derived answer on refresh. The browser checks use synthetic documents and offline provider fixtures. They exercise the product's handling of the answer, the evidence and the run lifecycle.

## Regression results

| Suite | Result |
|---|---|
| Backend including permission, provider, memory, retrieval and execution regressions | 478 passed, one existing optional Matrix skip. Three new cases cover create replay, cursor isolation, latest-run lookup, both retrieval engines and stale data. |
| New Assistant browser integration | 6/6 passed across the grouped workflows. The ordinary sessions check unexpected console errors and submission counts. The disconnection test allows the expected offline network error. |
| Existing UI | 13/13 browser and protocol checks, 22/22 shell workflows across eight sizes, and 7/7 window-management tests. |
| Frozen offline evaluations | Original AI 60/60. Routing 38/38 and 24/24. Original grounding 57/60 with the historical scorer and 58/60 with the source-bound scorer. Confirmation sets 43/44 and 27/27. |
| Build and static checks | Node 24 TypeScript and Vite production build, Ruff on touched Python files and Git whitespace checks passed. |

Reproduce the browser groups with the project interpreter and the existing offline runner. Run `verify_phase3.py assistant`, `browser` and `core`, then the P07.03.1 verifier with `--workflows-only`. The production frontend build must be present. [Assistant browser tests](../../../llm-os/tests/smoke/phase705.py) · [Backend regressions](../../../llm-os/tests/test_phase705_assistant.py) · [Frozen evaluation commands](../../../PHASE6_ACCEPTANCE.md#reproduction)

## Files changed

- **Frontend** — `os_frontend/src/api.ts`. Under `os_frontend/src/components/`, `AppShell.tsx`, `ConversationManager.tsx`, `conversations.ts`, `assistantApi.ts`, `useSavedRun.ts`, `apps/Terminal.tsx`, `apps/SavedRuns.tsx`, `MessageBody.tsx`, `EvidencePanel.tsx` and `shell.css`.
- **Backend** — under `llm-os/nanobot/api/`, `library.py`, `runs.py` and `run_service.py`. Under `llm-os/nanobot/session/`, `storage.py`, `run_store.py`, `continuity.py`, `retrieval.py` and `grounding.py`. The existing database schema supports these changes.
- **Tests and documentation** — under `llm-os/tests/`, `test_phase705_assistant.py`, `test_phase2_contracts.py`, `smoke/phase705.py`, `smoke/phase2.py` and `smoke/verify_phase3.py`. The changes also include this report, both master plans, the API reference and the UI polish backlog.

## Limits and Phase 7.06 handoff

Drafts expire on refresh or re-pairing. An unresolved delivery retains only its UUID in browser session storage and can use the original input again. Completed responses have no automatic regeneration action. The backend delivers progress events and a final response. Document discovery in the composer covers supported names in the current workspace directory or a typed subdirectory. Grounding retains its three-passage lexical limit and its measured misses. Safe rendering supports the documented Markdown subset.

P07.06 can reuse the workspace listing, confirmed index selection, document-scoped submit and versioned evidence contracts. It still requires separate authorization. Optional spacing and action styling are in the [polish backlog](../../../UI_POLISH_BACKLOG.md). P04.03 remains mandatory for Phase 10 under its original thresholds. This qualification used no live model.
