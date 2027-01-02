# Phase 5 database design and recovery

Phase 7.09 adds **schema 7**. The migration runs under the existing workspace lease. `approval_record` stores the rehearsal run ID, operation, relative target, optional destination and optional originating saved conversation. A preview writes the metadata and the awaiting-approval transition in one transaction. Deleting the origin deletes the linked rehearsal run, metadata, execution events and intent. The migration preserves existing rows. For older receipts, the reader uses available intent and transition records. Missing historical targets remain unknown. Approval credentials and proposed file contents stay in session memory. Restore a pre-upgrade backup before opening the database with an older binary. [Approval qualification](docs/ui-audit/phase-7.09/README.md).

Phase 7.07 upgrades schema 5 to **schema 6** under the same workspace lease and SQLite transaction. Existing rows keep their identities and revisions. Two nullable fields on `memory` hold an owner-defined subject and the originating user message ID. Removing the message clears the pointer. `memory_link(conversation,memory)` has a composite primary key, cascading foreign keys and a reverse index. Each link points to a canonical memory. Corrections and retention invalidate affected conversations in the same write transaction. Older binaries require a compatible pre-upgrade backup. [Memory acceptance](docs/ui-audit/phase-7.07/README.md).

Phase 6.1 upgrades schema 4 to **schema 5** in one transaction under the existing workspace lease. The first versioned passage receipt remains on each source row. Additional spans live in `source_passage(run,path,citation)` with a cascading composite foreign key to the source row. Current reads validate every referenced span and each source’s current bytes. History export includes additional receipts. Removing a source or conversation removes the additional receipts. A v4 application rejects v5. Restore a pre-upgrade SQLite backup for use with older software. [Grounding evaluation](PHASE61_GROUNDING.md)

For schema 4, current run reads and citation inspection share the indexed chunk lookup by document version and line span. Reindexing identical text with different chunk boundaries can retire an old span. Saved history remains historical. Deleting a saved conversation cascades its run identities, messages and events, ending duplicate protection for those identities. Temporary keyed executions have a separate 24-hour retirement policy. [Independent storage and recovery evidence](PHASE6_INDEPENDENT_REVIEW.md)

The paired desktop stores saved conversations in SQLite. Selecting a document workspace establishes a storage namespace. A digest of the normalized absolute root and the pinned filesystem device and file identity names the database. The enclosing OS profile identifies its owner. Pairing grants temporary access to that profile. The database filename and conversation IDs carry no authority on their own.

On Windows, selected workspaces use `%LOCALAPPDATA%\llm-os\memory\<scope>.sqlite3`. The application opens this file lazily. An unselected or rehearsal workspace uses a disposable sibling directory. Tests supply a private temporary directory. The application refuses overlapping document and history directories, reparse points and multiply linked database files. Windows account permissions protect the directory. SQLite data is plaintext. CLI and gateway retain their existing stores.

## Relationships

```mermaid
erDiagram
  CONVERSATION ||--o{ RUN : contains
  RUN ||--o{ MESSAGE : orders
  RUN ||--o{ SOURCE : observed
  CONVERSATION ||--o{ MEMORY : owns
  CONVERSATION ||--o{ IMPORT_SOURCE : imported_from
  DOCUMENT ||--o{ CHUNK : indexes
  CHUNK ||--o| TERMS : searchable
```

A source receipt can describe a direct read of an unindexed file. Its path and content version survive a normal index refresh. A retrieved citation links logically to a workspace-specific document, its version and a line range. Resolution requires a matching chunk and fresh authorized bytes. There is deliberately no foreign key from historical receipts to the mutable index.

## Schema version 4 · Durable desktop work

Version 4 keeps the Phase 5 conversation, run and message identities. On a dedicated connection under the exclusive runtime lease it replaces the run table to expand its status constraint. It copies existing IDs and sequence numbers, recreates the ordering and active-run indexes and checks foreign keys before committing. Foreign-key enforcement is suspended only on the private migration connection while the referenced table is replaced and is restored in a finally block. Old records have null Phase 6 metadata. Historical events and deadlines are never invented.

| Addition | Scope and purpose |
|---|---|
| run.fingerprint, deadline, started, finished, provider, model | The fingerprint compares canonical inputs for the existing unique conversation/client key. The OS data directory and pinned workspace scope that identity. Deadline includes queuing. Start and finish record observed transitions. |
| active_status, temporary_age | Bound admission queries and retirement of one-shot receipts. Saved identities survive for the lifetime of the conversation, including server restart. |
| run_event | Ordered integer primary key, run foreign key, fixed event kind and Unix timestamp. An index on run/sequence supports cursor reads. State triggers insert events inside the status transaction. |
| file_intent | Run primary/foreign key, rehearsal operation, relative target/destination, before/after byte hashes and source device/file identity. Approval credentials and replacement bodies stay out of the intent. |

The historical final assistant message is the saved response reference. Source receipts continue to carry version and line references. Current status reads revalidate source bytes and respect memory expiry. Temporary turns persist metadata under reserved internal conversations hidden from the saved conversation picker. Their bodies stay transient. Message IDs advance on actual execution so ordering follows execution and committed history.

**Rollback.** Stop the server and preserve a SQLite backup of the entire private workspace database before the first Phase 6 open. Preserve synthetic rehearsal bytes separately if the outcome needs review. To return to Phase 5, run checkpoint `36eff3ec1f347578285c142f8bef18752f73d4c0` in a separate checkout against a restored copy of the pre-upgrade database. Opening schema 4 with Phase 5 fails closed. Keep the v4 copy for recovery of work created after the backup. The database rollback cannot undo a filesystem publication. [State transitions and reconciliation](EXECUTION_ARCHITECTURE.md)

## Historical schema version 3

On first open the exclusive runtime lease protects the transactional upgrade. Version 2 copies existing message IDs into an AUTOINCREMENT table, recreates its ordering index, adds a persisted context cutoff and installs the terminal-state trigger. Previously invalidated v1 runs seed the cutoff. Earlier v1 deletions that left no trace cannot be reconstructed. Version 3 checks the four text primary keys inherited from SQLite rowid tables and rejects null identity on insert or update. A database that already contains an unidentified row is left intact for owner recovery. Foreign keys stay active throughout migration. The synthetic upgrade retained message ID 50 and allocated 51 on continuation. Back up the database before an upgrade. An older application rejects version 3. Use the pre-upgrade backup for rollback. [Independent review](PHASE5_INDEPENDENT_REVIEW.md)

T, I and R denote SQLite TEXT, INTEGER and REAL. Times use Unix seconds. Child foreign keys cascade on parent deletion. The exact constraints and SQL are in [storage.py](llm-os/nanobot/session/storage.py).

| Table and owner | Columns, keys and constraints | Access pattern and lifetime |
|---|---|---|
| conversation, workspace | id T primary key, title T, created R, revision I, context_floor I | Revision guards asynchronous work. The cutoff prevents automatic memory reconstruction from earlier runs after invalidation. |
| run, conversation | seq I primary key, id T unique, conversation T FK, client T nullable, status T checked, created R, error T, usage T JSON, memory_context I | Unique (conversation,client) prevents duplicate submission. Partial unique index allows one running turn per conversation. Composite (conversation,seq) supports recent turns. Memory dependency records whether derived output can be reused, needs invalidation, or has been removed. |
| message, run | id I primary key AUTOINCREMENT, run T FK, role T checked, body T JSON | Index (run,id). Cursor values advance beyond deleted committed IDs. The ordered body retains safe tool call/observation associations and recognized legacy timestamp and record ID. |
| source, run | run T FK, path T, version T, citation T nullable, path_key T | Primary key (run,path). Index (path_key,run) locates affected conversations during removal. Normalized keys handle Windows path spelling. Receipts distinguish actual reads from mentions and listings. |
| memory, conversation | id T primary key, conversation T FK, category T checked, body T, provenance T, reviewed I, created/updated R, expires R nullable, revision I, through_seq I | Index (conversation,updated). A partial unique index permits one summary per conversation. A fact or project note belongs to the conversation. Import assertions begin unreviewed. |
| import_source, conversation | name T primary key, digest T, legacy_key T unique nullable, metadata T JSON, conversation T FK | One receipt per selected legacy relative file. A changed file or colliding identity produces a conflict. Deleting the imported conversation removes its receipt so an intentional re-import is possible. |
| document, workspace | id T primary key, path T, version T, lines I, overlap I, path_key T unique | One opted-in path per workspace. Changed bytes or chunk settings trigger replacement. Rebuild can remove paths dropped from the selection. |
| chunk, document | id I primary key, document T FK, start_line/end_line I, text T | Unique (document,start_line). Lines are one-based and inclusive. Removing a document deletes its chunks. |
| terms, workspace when FTS5 exists | FTS5 external content index on chunk.text with chunk.id as rowid | Insert/delete triggers update the inverted index in the same transaction. SQLite manages shadow tables. The fallback scans bounded chunks. |

Requests have a separate transient audit ID. A client UUID detects repeated submissions. A new run UUID identifies the durable attempt. An ordered message ID also identifies its transcript event. A tool-call ID is meaningful inside its run. Provider tool IDs, transport audit IDs, pairing codes and approval receipts have different lifetimes. Approval authority stays ephemeral in the existing permissions layer.

## Writes, readers and interruptions

- Every operation opens and closes its own connection with foreign keys enabled. Snapshots use an explicit read transaction. A writer uses `BEGIN IMMEDIATE` and a one-second busy timeout. Synchronous HTTP handlers run in FastAPI's worker pool. Async turns move storage operations to worker threads.
- Creating a run and recording its prompt is one commit. Provider work runs outside that transaction. The terminal commit validates the conversation revision, checks selected evidence and writes messages, receipts, counters and outcome together. A failed operation preserves the prompt and a typed terminal status where possible. Short final source rechecks occur inside the commit to narrow the interval in which an excerpt could change.
- A per-database OS lease prevents competing runtimes from reconciling each other's work. Within the same runtime, SQLite serializes writers. A duplicate client UUID or second active turn returns conflict. No automatic replay follows a timeout, an uncertain outcome, restart or reconnect.
- Recovery marks old running records interrupted on first open. Completed, failed, interrupted, cancelled, uncertain and imported have distinct meanings. Protocol-tested cancellation covers cancellation of the server coroutine. Closing a tab does not guarantee cancellation of a running operation.
- Refresh reads and replaces a bounded selection in one transaction. An invalid oversized document rolls back the entire batch. Import commits a complete selected file and its receipt together. Consolidation commits only against the revision used to build the summary. Generation failure leaves the old summary and original transcript intact.
- Initialization accepts an empty database or the current schema. A nonempty unversioned database or unsupported version fails closed. A database removed during an active runtime produces an error. After a clean restart an absent file initializes a new, empty store. Keep a backup to recover historical data.

The initial journal choice is SQLite's default DELETE mode. In the recorded local 32-transaction experiment DELETE took **105.2 ms** and used **16,384 bytes** across open files. WAL took **20.3 ms** and **189,336 bytes**. WAL improved this synthetic write burst. A single active turn per conversation and two principal durable writes per turn make the simpler snapshot and recovery procedure practical here. Consider WAL again for measured concurrent-read stalls. The benchmark covers a sequential write/read workload. [Raw measurements](llm-os/evals/reports/phase5.json)

### Findings from independent verification

Message pages now walk the existing ordered run and message indexes, batch source authorization checks, and continue past hidden rows until the page is filled or history ends. Recent context fetches messages and receipts in two batched queries. At 10,000 seeded messages, latest-page median decreased from 12.172 to 1.151 ms and SQL SELECT count fell from 29 to 4. Recent-context selection fell from 37 SELECTs to 7. The final page plan uses both range indexes without a temporary sort. Conversation listing still sorts by creation time. The review measured no need for an additional listing index.

A reader holds a consistent snapshot while checking expiry and serving data. Actual expiry takes a write transaction to remove derived state. An uncommitted writer no longer prevents ordinary readers from seeing the last committed version. Shutdown waits for active transactions in a worker thread, releases the lease and rejects late callbacks from that runtime. A database trigger permits a running row to transition only to an appropriate terminal state. Forced aborts during a cascading delete and an index replacement preserved original rows and postings. [Measurements](llm-os/evals/p5_review/scale-after.json)

## Import, backup and rollback

The v1 importer accepts a selected `sessions/*.jsonl`, `memory/MEMORY.md` or `memory/HISTORY.md`. It verifies a regular local source and reads at most two million bytes. It reports counts and rejected or unmapped line numbers without printing message bodies. It preserves recognizable metadata and parseable per-message timestamps. Unknown fields, malformed rows and oversized records remain in the original. A legacy file can contribute up to 10,000 input lines. Identical message text with different identities can represent a genuine repeated turn. Only repeated explicit IDs and repeat imports are deduplicated. A Markdown record retains legacy provenance until reviewed. Imported transcript events are available for inspection and export and are excluded from automatic model context.

From the backend directory, with a **synthetic copy** and separate existing document workspace:

```powershell
.\.venv\Scripts\python.exe -m nanobot.session.import_legacy --workspace "$env:TEMP\p5-demo\docs" --data-dir "$env:TEMP\p5-demo\history" --legacy-root "$env:TEMP\p5-demo\legacy" --file sessions/demo.jsonl
```

Repeat the same command and inspect the skipped flag. A changed receipt requires explicit inspection. The original files remain the rollback path for CLI/gateway. A partial import can simply be retried. For an erroneous imported conversation, review its export first, then delete its conversation by ID in the paired application.

For database recovery, close the workspace server. Preserve the original database and companions together. Use Python's `sqlite3.Connection.backup` to create a consistent copy in a **new** private directory, keeping the hashed filename. Open the copy against the same pinned document workspace, run `PRAGMA integrity_check` and `PRAGMA foreign_key_check`, and compare conversations, messages and receipts. The automated restore test checks export equality after exactly this procedure. Use a verified copy before replacing an active store. JSON export is a readable transcript interchange format. Full database recovery uses the SQLite snapshot.

Clearing history deletes logical conversation, memory, index and receipt records. Application database and lease files can remain. Deleted bytes may survive in SQLite free pages, journals, filesystem snapshots, backups and user-downloaded exports. The tests verify logical deletion. Physical erasure and backup retention belong to the OS owner.

## Exact totals for memory pages

The memory page query runs inside the existing conversation snapshot. It reads the filtered, ordered page first. A short nonempty page proves the total equals offset plus returned rows. An empty first page proves the total is zero. A full page or an empty page beyond the first requires the exact filtered count in the same transaction. The visibility predicate covers canonical memories and explicit links. The existing expiry purge, Unicode folding, revision checks, schema and indexes apply. [Dataset, boundary cases and writer controls](docs/performance/phase-8.05/README.md)

## Incremental index measurement

An explicit selection revalidates and hashes each bounded file. Unchanged content and chunk settings skip chunk replacement. On a changed source, the splitter counts the Unicode characters and newline separators of removed trailing lines before producing the final span. The 3,000-character constraint, overlap, FTS triggers, transaction boundaries, versioned passage IDs and explicit rebuild/deletion semantics are preserved. [Index and ranking evidence](docs/performance/phase-8.08/README.md)

## Integrated pagination and indexing verification

A fresh traversal compared all 5,000 synthetic task identities with their SQLite sequence order. Deleting the only item on a memory page beyond offset zero produced an empty page with the exact remaining total of 20. The indexing review exercised a transaction interrupted during rebuild and a source modified immediately after the authorized read. The stored version must still match a fresh read before evidence can be used. [Pagination](docs/performance/phase-8.10/pagination.json) · [Index and restart checks](docs/performance/phase-8.10/edges.json)

## P09 file intent experiment

The experiment reused the existing run, approval_record, file_intent and run_event tables. Original bytes stayed in ephemeral memory. Five process-death cut points reproduced interrupted, uncertain and completed records as appropriate. The retained database requires no P09 migration. [Phase 9 evidence](PHASE9_COMPLETION_REPORT.md)


## P09.03 storage review

A snapshot marker was absent from the synthetic application database. The candidate nevertheless asked NTFS for an overwrite transaction whose rollback data is stored independently of SQLite. The application's expiration and storage limits could not govern that copy. No database schema change or migration was retained. [Independent review](PHASE9_INDEPENDENT_REVIEW.md) · [Windows experiment](docs/phase-9/phase-9.03/README.md)
