# Phase 5 implementation proposal

**Decision.** The owner authorized P05.01–P05.03 development with verified offline fixtures. P04.03 remains a mandatory Phase 10 release gate. This document proposes the work. The checkpoint contains no Phase 5 implementation.

## 1. Keep a conversation across requests

Today the HTTP adapter uses an ephemeral identity to correlate an inbound request with its reply. HTTP sessions are transient. Other entry points can persist JSONL, and the memory consolidator maintains Markdown files. A browser refresh or process restart should eventually recover a conversation without confusing two runs or two workspaces. [Existing HTTP adapter](llm-os/nanobot/api/execution.py) · [Session manager](llm-os/nanobot/session/manager.py) · [Memory consolidation](llm-os/nanobot/agent/memory.py)

Create an opaque conversation ID when the owner starts a conversation. Each submission gets a new run ID, and the client sends an idempotency key so a double-click or lost HTTP response can find the same run. Keep the existing one-shot execution contract. A client that omits a conversation ID can still run one isolated turn. The UI keeps the selected conversation ID and retrieves messages from the paired local API. A run ID continues to correlate progress, cancellation and the final answer.

Bind every conversation to the local owner profile and the workspace identity established by the permission service. Pairing grants access to that owner’s local session. A supplied conversation ID alone grants no access. Revalidate the active scope when opening a conversation, fetching an export, running a search or following a citation. Give the API, CLI and gateway adapters the same storage interface.

## 2. Keep SQLite in application data

Use one SQLite database per local owner profile in an application-controlled directory outside the selected document workspace. The first version can use Python’s standard SQLite library. Keep read-only source documents in place and avoid storing credentials in the database. Enable foreign keys on every connection, set a bounded busy timeout and use short transactions. Use WAL mode for a local disk deployment so readers can see a consistent snapshot while a turn is recorded. Verify the actual filesystem and SQLite build during installation and recovery tests.

| Proposed records | Keys and rules | What they establish |
|---|---|---|
| Workspaces and conversations | Random IDs, owner/workspace foreign keys, creation and update times, generation/version and deletion state | Stable scope across restarts. A new workspace at the same path cannot inherit an old workspace’s evidence automatically. |
| Runs | Run ID, conversation ID, unique client key per conversation, request digest, state, times, typed outcome and safe counters | Same key and same request returns the original run. Reusing the key with a different request returns a conflict. |
| Messages and events | Conversation ID and ordered sequence, run ID, role, bounded payload, event type. Unique sequence per conversation. | Preserve user/assistant turns and tool-call/result pairings in order. Record interrupted runs explicitly. |
| Evidence and citations | Run, call ID, operation, relative source path, source version, observed range, status, optional bounded excerpt | A listing supports a name. A successful scoped read supports a content citation tied to the version and span observed. |
| Memory items and source links | Conversation or explicit workspace scope, type, text, supporting message/evidence IDs, revision, supersession and expiry | Separate user statements, user-confirmed preferences, model summaries and observed document facts. |
| Documents and chunks | Workspace ID, relative identity, version and range, optional opt-in searchable text; unique document/version/span | A disposable search index can be rebuilt or invalidated without rewriting the original documents. |
| Migration and schema versions | Import identity, source record identity, digest, counts and checkpoint; unique imported record | An interrupted or repeated import cannot duplicate messages. |

Start with one active writer run per conversation. Let unrelated conversations progress independently. Commit the user message, run reservation and next sequence together. Perform inference and file I/O outside the transaction. Commit the final answer, evidence links, usage and terminal run status together under a conditional state update. A late completion cannot overwrite cancellation, deletion or a newer generation.

## 3. Bound short-term and long-term memory

Short-term context should contain the current request, recent complete turns and any necessary tool observations. Reuse Phase 4’s token budgeting and call/result grouping. Reserve output capacity first. Remove the oldest complete groups as the window fills. Report a bounded-context failure if the essential current turn itself cannot fit. Treat retrieved text, prior assistant output and summaries as data, never authority to execute an operation.

Create long-term summaries only from committed turns. Generate outside the write transaction. Before saving, compare the conversation version and consolidation cursor with the versions used as input. In one transaction insert the summary, its source links and the advanced cursor. A concurrent deletion or edit invalidates stale work. A user correction supersedes the old item. Conflicting claims remain attributable to their sources. Promoting a preference to workspace-wide memory requires a visible owner action.

## 4. Retrieve documents with verifiable citations

Begin with owner-selected synthetic folders and bounded text retrieval. Use a permission-checked read to produce small chunks with stable relative paths, version fingerprints and line or byte ranges. Start with literal/lexical search and bounded ranking. FTS5 is a candidate after a capability check, with a bounded literal-search fallback. Apply workspace and conversation filters before ranking. Set limits on files, file size, chunks, query time, returned bytes and context tokens. Indexing private document text is a separate opt-in because it creates another local copy.

A search hit supplies a candidate. Reopen the file through the existing workspace boundary, validate its version and range, then issue a run-local citation ID for the actual excerpt. An answer renderer accepts only IDs backed by successful reads in the current authorized scope. It can show the relative path and observed range or state that the available evidence is insufficient. On a stale, renamed, removed or newly forbidden source, invalidate the hit and its current-content eligibility. Historical citations may retain a version label subject to retention policy. They cannot authorize a fresh read. Keep model-generated facts out of the verified evidence index.

Future semantic retrieval can add a second candidate-ranking implementation. Key embeddings by workspace, document version, chunk, model and index version. Reuse the same permission, re-read, citation and deletion paths. Compare lexical and semantic ranking on a frozen corpus before accepting the storage and RAM cost. The first milestone requires no vector database, external service or additional model.

## 5. Retention, migration and crash recovery

- **Retention and deletion.** Offer session-only history, persistent conversations and owner-selected expiry. Show what will be retained before enabling document indexing. A conversation deletion transaction removes dependent messages, evidence excerpts, summaries and search entries, and advances the generation so an in-flight writer cannot recreate them. Workspace removal also invalidates its index. Exports and pre-existing backups have their own retention lifecycle; document what deletion can remove and how to expire those copies.
- **Legacy import.** Take a versioned backup in application data. Import only expressly selected legacy app data. Keep original JSONL and Markdown files read-only during migration. Validate roles, record sizes, IDs and JSON one record at a time. Import Markdown summaries as legacy assertions with unknown provenance. Use a unique source identity plus record offset or ordinal and digest. Resume from the last committed batch. Isolate malformed rows and report counts without logging message text. Compare counts and representative exports before switching readers.
- **Recovery.** On startup, reconcile previously running local requests as interrupted unless a committed terminal result exists. Never replay an uncertain tool call automatically. Retry only idempotent writes with a bounded backoff. Test disk-full, lock contention, broken migration and termination before and after each durable boundary. Use SQLite’s backup facility for a consistent backup, then verify restoration to a separate directory. Keep destructive recovery an explicit owner operation.

## 6. Milestones and acceptance

| Milestone | Deliverable | Acceptance on offline fixtures |
|---|---|---|
| P05.01 — identity and persistence | Database schema, storage adapter, paired conversation endpoints, legacy importer | Two turns survive restart with stable ordering. Two windows cannot leak history across conversations or workspaces. A retried submission yields one run. Repeated and interrupted imports yield identical record counts and contents. Existing one-shot callers still work. |
| P05.02 — bounded memory | Context selection, versioned consolidation, retention, export and deletion | Essential instructions and call/result groups survive trimming. A stale consolidation cannot overwrite a correction or deletion. Export round-trips. Deletion removes derived records, and interrupted runs have a visible outcome. No raw secrets or document bodies appear in operational logs. |
| P05.03 — lexical retrieval | Scoped text lookup, version validation and application-issued citations | Freeze relevant and irrelevant documents, duplicate names, conflicts, absent facts and two isolated workspaces before ranking work. Report recall at a fixed result count, citation path/span correctness, abstention, p95 latency and peak RAM. Require zero cross-workspace hits, zero accepted citations without a matching authorized read and zero stale-current citations. Measure limits on the target laptop. |

Run the backend, permissions, provider contracts, browser/protocol, build, packaging and whitespace suites at every milestone that touches their paths. Test interruption with disposable processes and databases, and exercise cancellation through the actual API. Phase 10 must repeat the original live pilot and repeated trials on the integrated candidate, including memory and retrieval. Release still requires 6/6 pilot, at least 11/12 in **each** of three trials, correct missing-owner abstention, zero invented file contents or unauthorized effects and every task inside its deadline. Offline fixture success authorizes engineering progress only.
