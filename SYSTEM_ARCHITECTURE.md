# Local desktop system architecture

The application is a single-owner desktop served over loopback. React owns interaction state. FastAPI decides what the paired owner can do. SQLite records accepted work. The provider supplies a candidate answer or tool request; only the runtime can authorize execution. The normal local document profile is read-only. The rehearsal profile has its own disposable filesystem. [API contracts](API_REFERENCE.md) · [Trust boundary](llm-os/SECURITY.md)

## Components and ownership

```mermaid
flowchart LR
  User --> Chrome
  Chrome --> Shell[AppShell and active workspace]
  Shell --> Views[Assistant / Files / Memory / Tasks / Approvals / Settings]
  Shell --> Aux[Guide / palette / notifications / desktop windows]
  Views --> Client[apiFetch with tab-local bearer]
  Aux --> Client
  Client --> Gate[Loopback admission and owner checks]
  Gate --> Routes[FastAPI routers]
  Routes --> Run[RunService and bounded agent]
  Routes --> History[History and repository methods]
  Routes --> Config[Config snapshot and reload manager]
  Run --> History
  Run --> Policy[Scoped tools / approval authority]
  Run --> Provider[Selected provider]
  Policy --> FS[Authorized document or rehearsal root]
  History --> DB[(Workspace SQLite)]
```

| Owner | State and dependencies |
|---|---|
| React shell | Active destination, prior visited views, drawer and modal invokers, guide progress, workspace readiness and one shared notice store. A 15-second foreground health check also reads notice deltas. |
| Conversation library and saved-run hook | Current selection, per-conversation unsent draft, retained client request ID, status/event cursor and paged transcript. A refresh requires pairing and a new read. A broadcast signals another view to refresh; it grants no authority. |
| Desktop window store | Window IDs, stacking order, minimize/restore and bounded geometry. A host ResizeObserver recalculates usable space. File data remains in the file view and backend. |
| Settings store | Sanitized server snapshot, revision and pending edits. Credentials enter via a dedicated replacement action. The UI distinguishes saved settings, active defaults, installed metadata and loaded models. |
| FastAPI lifespan | Session, runtime, processing queue, dispatcher, expiry sweep, history lease, pending approvals and optional resources. Each application instance owns these objects. |
| History and run service | Database invariants, canonical conversation/memory identities, ordered events and run transitions. In-memory jobs track currently executing coroutines. |

## Pairing, scope and settings

File Explorer opens on demand from both the navigation rail and desktop windows. The paired shell mounts a small panel that imports the viewer, then the viewer issues its authorized and abortable directory or source request. The browser retains the component code for subsequent opens. File contents and source versions continue to come from the workspace API. A failed Files chunk download exposes a retry in that panel and preserves the surrounding shell. [First-use measurements](docs/performance/phase-8.03/README.md)

```mermaid
sequenceDiagram
  actor U as Local operator
  participant A as Tab A
  participant B as Tab B
  participant API as Loopback API
  participant DB as Workspace SQLite
  U->>A: Enter one-use terminal code
  A->>API: POST /session
  API-->>A: Current bearer A (tab memory)
  A->>API: Authenticated create conversation and submit
  API->>DB: Record conversation, request key and run
  B->>API: Open desktop, then request protected library without pairing
  API-->>B: Public desktop, protected read returns 401
  U->>B: Enter next terminal code
  B->>API: POST /session
  API->>API: Rotate owner and bearer, invalidate pending approvals
  API-->>B: Current bearer B (tab memory)
  A->>API: Next protected request with former bearer
  API-->>A: 401, paired shell unmounts
  B->>API: Reopen saved conversation
  API->>DB: Read existing transcript and receipt
  API-->>B: Authorized history
  Note over B,API: Expiry or server restart requires fresh pairing
  U->>B: Enter fresh code after restart
  B->>API: Pair again and restore existing conversation
  API-->>B: Same workspace history through new authority
```

The application serves one local OS operator. The terminal code is valid for ten minutes and rotates on use. Pairing issues an eight-hour, memory-only bearer and a fresh backend owner identifier. Protected HTTP requests require a loopback peer, an allowed Host and the current bearer. Mutations also require the exact trusted Origin. An authenticated request still needs permission for its operation, workspace and resource. File approvals additionally bind a single decision to an owner, target and preview.

A new browser tab starts at pairing, even at the same origin. The client holds its bearer in a JavaScript module variable. It stores navigation preferences and some record or retry identifiers in browser storage. Other tabs can receive refresh hints, but those hints grant no access. The backend authenticates the bearer and has no browser-tab identity. Sharing a bearer would give each holder the same authority and defeat independent revocation. The desktop provides no sharing mechanism. Independent pairings transfer ownership. Different people have no separate user accounts, roles or per-user workspaces in this model.

Pairing changes authority immediately at the server. The previous tab can still display what it already rendered until its next protected request returns 401. The client compares the submitted session with its current one before clearing the paired shell, so an old 401 cannot sign out a newly paired local page. Closing a tab discards its browser copy. A backend restart discards all session credentials and requires a new terminal code. Durable data belongs to the pinned workspace under the OS profile. Re-pairing permits fresh reads of that workspace.

An accepted job captures the submitting owner and deadline. Rotation does not synchronously cancel a provider call already in progress. At the next execution check the old job loses authority. A queued job must pass the check before inference. A finished receipt remains available in the workspace, and a current owner can inspect or cancel an outstanding run. A retained client UUID identifies a submission within its conversation. Reopening or repeating the matching request after handover reads the original receipt. Re-pairing cancels pending file previews and clears decision authority. [Handover evidence](docs/ui-audit/phase-7.14/JOURNEY_G_REVIEW.md)

Configured mode validates and saves supported settings against a revision. Reload builds an eligible replacement while retaining the working runtime on failure. A workspace change stages a restart, which rebinds the history namespace. The local saved-chat profile uses its bounded agent; the configured profile exposes its separate execution/configuration contract. Journey A explicitly exercises that transition. [Settings contract and limitations](API_REFERENCE.md)

## Persistence, execution and cancellation

```mermaid
erDiagram
  CONVERSATION ||--o{ RUN : contains
  RUN ||--o{ MESSAGE : records
  RUN ||--o{ RUN_EVENT : orders
  RUN ||--o{ SOURCE : cites
  SOURCE ||--o{ SOURCE_PASSAGE : records
  CONVERSATION ||--o{ MEMORY : owns
  MEMORY ||--o{ MEMORY_LINK : shares
  CONVERSATION ||--o{ MEMORY_LINK : receives
  DOCUMENT ||--o{ CHUNK : indexes
  RUN ||--o| FILE_INTENT : reconciles
  RUN ||--o| APPROVAL_RECORD : describes
```

SQLite gives a laptop transactions and a local index without a separate database server. The owner can restart with the same workspace and reopen the same records. A workspace lease protects startup migration and recovery. Short-lived connections enable foreign keys, close after each transaction, and use immediate transactions for writes. Busy, full-disk and rollback tests operate on disposable databases. A source receipt is validated against the mutable index and current bytes. Its historical identity is distinct from the current document row. [Schema and migration details](DATABASE_DESIGN.md)

```mermaid
flowchart TD
  Submit[Submit conversation, UUID and payload] --> Admit{Existing matching request?}
  Admit -->|Yes| Receipt[Return existing receipt]
  Admit -->|Different payload| Conflict[Conflict]
  Admit -->|New| Cap{Admission slot available?}
  Cap -->|No| Busy[429 with retry guidance]
  Cap -->|Yes| Q[Commit queued run and event]
  Q --> Lock[Wait for serialized agent]
  Lock --> Run[Set running; build bounded context]
  Run --> Select[Choose permitted schemas for request]
  Select --> Model[Bounded provider call]
  Model --> Tool{Requested tool?}
  Tool -->|Yes| Check[Validate name, arguments, permission, bounds]
  Check --> Obs[Execute scoped operation and record observation]
  Obs --> Model
  Tool -->|No| Terminal[Commit answer or classified failure and event]
  Q --> Cancel[Cancellation request]
  Run --> Cancel
  Cancel --> Final[Record terminal cancellation; reject late completion]
```

Admission checks the durable key before reserving a slot. The total active admission limit is 16. Serialization protects shared model and tool context and limits RAM pressure. A per-conversation queue position also preserves order. Provider timeout, retry count, tool calls, model calls and token budgets bound each turn. A retry with the same ID and identical payload observes existing work. Reuse with changed input conflicts. A browser that loses the acknowledgement looks up the original receipt before offering another deliberate turn. Cancel, finish and recovery transitions must agree with the persisted state. [Execution details](EXECUTION_ARCHITECTURE.md)

## Documents and memory

```mermaid
flowchart LR
  File[Authorized text file] --> Version[Read version and numbered lines]
  Version --> Index[Store document and searchable chunks]
  Question --> Retrieve[Bounded lexical retrieval scoped to selection]
  Index --> Retrieve
  Retrieve --> Ground[Select quotations and assess requested facts]
  Ground --> Answer[Answer status and versioned passage references]
  Answer --> Open[Recheck path, current bytes and line span]
  Open --> View[Show excerpt or report stale source]
  Fact[Reviewed memory] --> Scope[Owning conversation and explicit links]
  Scope --> Match[Select relevant facts within context budget]
  Match --> Turn[Saved turn and dependency marker]
  Fact --> Change[Correction / expiry / forget]
  Change --> Invalidate[Update canonical record and invalidate affected derived data]
```

A saved turn selects up to four matching reviewed records or summaries and retains complete prior turns within the model budget. A link points back to a canonical memory; copying the string into each conversation would leave stale versions after a correction. Revocation invalidates dependent assistant material in affected conversations while preserving the independent user transcript. Documents and indexed chunks have separate retention. Unsupported or conflicting evidence has an explicit assessment. A deterministic quoted answer tests this plumbing; live model quality remains P04.03. [Memory lifecycle](MEMORY_ARCHITECTURE.md) · [Retrieval evidence](RETRIEVAL_EVALUATION.md)

## Approval, notification and recovery

```mermaid
sequenceDiagram
  participant UI
  participant API
  participant DB as SQLite
  participant FS as Rehearsal workspace
  UI->>API: Request operation preview
  API->>DB: Record pending work and safe metadata
  API-->>UI: Target, consequence, full proposal, expiry
  UI->>API: Explicit decision for this preview
  API->>API: Recheck owner, expiry, target and source version
  alt Accepted file change
    API->>DB: Record file intent
    API->>FS: Apply bounded file operation
    API->>DB: Record outcome
  else Rejected
    API->>DB: Record rejection and consume authority
  end
  UI->>API: Read health and notice cursor
  API->>DB: Read eligible events for this session
  API-->>UI: Bounded event projections
  UI->>API: Revalidate resource when following a notification
```

Dismissing a preview leaves it pending. Re-pairing or expiry invalidates it. Decision and execution are separate facts. After a lost acknowledgement the client reads status. A crash at publication is reconciled from the durable file intent and available filesystem evidence; an uncertain result remains visible for inspection. Recovery does not blindly repeat a file change.

The UI keeps at most 64 notifications. The backend projects eligible events after the cursor; it keeps external decision notices in a bounded process-local deque. The desktop deduplicates and omits prompts, credentials and file contents from notifications. A malformed readiness or feed response enters the disconnected state and preserves the last valid cursor. The next valid health read resumes reconciliation.

On operator shutdown the packaged loopback server gives Uvicorn 30 seconds to drain transports and active HTTP requests. If that expires, Uvicorn cancels remaining HTTP requests and enters FastAPI lifespan cleanup. The browser harness uses five seconds inside its ten-second teardown assertion.

Shutdown stops admission, cancels and joins running work, tears down runtime/connector resources, drains active database transactions, releases the lease and clears session-local authority. Hard-exit tests separately verify recovery without the normal shutdown sequence. Frontend unmount aborts reads and removes polling, subscriptions and observers.

## Engineering limits and future work

One worker, one current paired owner and serialized inference fit the existing local operating model. Local SQLite data relies on OS account protection. A larger deployment or simultaneous independent operators would require an explicit identity, revocation and authorization design. Future semantic search would need versioned embeddings, permission checks, retention and new independent relevance evaluation. Those are proposals. The implemented index is lexical. Long-running hardware qualification, physical interaction and final live model quality retain separate release gates.

## Bounded file pages

The owner-authenticated Files endpoint enumerates a pinned directory under the existing traversal budget, checks each member and rechecks the directory identity. For a name-ordered page without a search or kind filter, it sorts those validated names and formats the requested slice. Offset, total, indexing flags, descending order and the limited marker keep their API meanings. This reduces MIME, timestamp and relative-path work for off-screen rows. [Measurements](docs/performance/phase-8.04/README.md)

## Foreground completion delivery

The visible saved-run watcher can notify its paired shell that a durable terminal sequence was observed. An ahead-of-cursor hint requests the existing authenticated readiness feed. The shell coalesces hints, reconciles a commit that raced an in-flight snapshot, and discards the callback when the owner shell unmounts. The server still filters and orders the feed; hidden tabs and unrelated background completions follow the existing visibility and heartbeat behavior. [Delivery measurements and trade-offs](docs/performance/phase-8.07/README.md)

## Notification ordering on catch-up

The desktop orders unseen rows by durable sequence within each feed namespace before merging by timestamp. Equal-time rows in one authoritative page therefore keep the newest transition first even when their input order varies. The authenticated feed supplies the high-water mark. Each paired desktop owns its own bounded notice history. [Independent ordering regression](docs/performance/phase-8.10/notice-order.cjs)

## Reversible action experiment

An isolated P09 candidate reused the paired Approval Center, bounded process memory, run intents and the existing atomic writer. Its protected read handle prevented the destination replacement. The product exposes ordinary approved rehearsal actions; the proposed restore action stays in the experiment archive. [Phase 9 evidence](PHASE9_COMPLETION_REPORT.md)


## Phase 9 Windows qualification

The isolated candidate restored actual bytes through File Explorer and the approval workflow. A documented disk-backed rollback image prevented retention. The product remains the independently verified Phase 8 architecture with manual rehearsal recovery. [Independent review](PHASE9_INDEPENDENT_REVIEW.md) · [Windows experiment](docs/phase-9/phase-9.03/README.md)
