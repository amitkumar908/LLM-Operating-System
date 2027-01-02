# Desktop execution and recovery

## Final grounded saved-turn path

```mermaid
flowchart TD
    A[Paired request and retained client identity] --> B[Admit one durable run]
    B --> C[Interpret each requested fact and subject]
    C --> D[Rank bounded SQLite passages against those facts]
    D --> E[Read authorized current bytes and propose exact quotations]
    E --> F[Check subject, relation and quoted value in its statement]
    F --> G{Status claim?}
    G -->|Yes| H[Compare compatible states within the same task and stated time or stage]
    G -->|No| I[Compare the requested values and their polarity]
    H --> J[Classify support, missing facts, ambiguity or disagreement]
    I --> J
    J --> K[Commit answer and versioned passage receipts]
    K --> L[Revalidate source bytes and spans on replay or inspection]
```

A relation phrase is consumed once per clause. An ownership question can still request a fee in a second clause. An explicit historical or stage difference can explain two status observations. Two incompatible states for the same task and period produce a disagreement with the original source statements. The execution status and the factual assessment remain independent. [Final qualification](PHASE6_ACCEPTANCE.md)



The admission service returns the run ID and whether this caller created it. This lets the synchronous compatibility route distinguish a creator from a duplicate observer during disconnect. The client resolves an ambiguous submission by UUID before releasing that identity for its next deliberate turn. [Independent lifecycle review](PHASE6_INDEPENDENT_REVIEW.md)

Phase 6 extends the paired desktop. A request belongs to one conversation within the OS owner's pinned workspace. The CLI, gateway and optional integrations retain their existing profiles. Phase 4 inference budgets, capability checks and the agent ordering lock still apply.

## Before Phase 6

```mermaid
sequenceDiagram
    participant B as Browser
    participant H as POST /execute
    participant Q as MessageBus
    participant A as AgentLoop
    participant P as Provider and tools
    B->>H: Prompt
    H->>Q: InboundMessage with fresh correlation ID
    Q->>A: Consumer creates dispatch task
    A->>P: Acquire processing lock and run bounded turn
    alt HTTP deadline
        H-->>B: 504 and remove reply future
        B->>H: Retry creates another identity and task
    end
    P-->>A: Result
    A->>Q: OutboundMessage
    Q-->>H: Dispatcher resolves matching live waiter if present
```

The lifespan owned the inbound consumer, outbound dispatcher, provider and expiry sweep. The agent tracked dispatch tasks, consolidation and children. It could cancel a session and join tasks at shutdown. Dropping the HTTP future had no corresponding cancellation or durable transition. Inference or a previously dispatched effect could finish after the caller exited. The separate Phase 5 saved-turn route committed prompts, reads and outcomes in SQLite. Its uniqueness constraint rejected repeat client IDs. Its first-open recovery interrupted running rows. The one-shot route had no durable retry key or outcome. Approval authority was single-use and process-local.

## Phase 6 architecture

```mermaid
flowchart LR
    UI[Paired Terminal and Actions] --> H[Local admission and typed API]
    H --> S[RunService]
    S --> DB[(Workspace history · schema 5)]
    S --> L[Existing agent ordering lock]
    L --> A[Saved context or one-shot adapter]
    A --> P[Budgeted provider and read-only tools]
    A --> DB
    H --> V[Ephemeral single-use approval]
    V --> I[Durable file intent]
    I --> F[App-created rehearsal workspace]
    F --> DB
    DB --> UI
```

```mermaid
sequenceDiagram
    participant B as Browser
    participant H as Paired API
    participant D as SQLite
    participant W as Owned task
    B->>H: Submit with client UUID
    H->>D: BEGIN IMMEDIATE, check key and capacity
    alt First admission
        D-->>H: Commit queued run and ordered event
        H->>W: Schedule under shared FIFO lock
    else Equivalent retry
        D-->>H: Existing run ID
    end
    H-->>B: Identity and Location
    W->>D: Start and append saved prompt
    W->>W: Check session, deadline, cancellation and budgets
    W->>D: Commit outcome, transcript and receipts
    B->>H: GET status and events after cursor
    H-->>B: Committed state and current authorized result
```

SQLite owns durable state. The in-process task map owns scheduling and cleanup. The browser produces requests and the lock admits one inference consumer at a time. The existing bus consumers remain under runtime health supervision. Desktop requests receive the result of their particular owned task. Both compatibility routes delegate admission to the scheduler. A wait timeout cannot enqueue another execution.

## State and ownership

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    queued --> awaiting_approval
    queued --> cancelled
    queued --> failed
    queued --> interrupted
    awaiting_approval --> running
    awaiting_approval --> rejected
    awaiting_approval --> cancelled
    awaiting_approval --> failed
    awaiting_approval --> interrupted
    running --> cancelling
    running --> completed
    running --> failed
    running --> cancelled
    running --> interrupted
    running --> uncertain
    cancelling --> cancelled
    cancelling --> interrupted
    cancelling --> uncertain
```

Admission owns the queued row. The worker owns start and normal completion. The paired operator can request cancellation. The approval resolver owns the transition from preview to effect. The database lease holder owns restart reconciliation. SQLite guards each edge and emits the ordered event in the state transaction. Imported history is terminal. A finished state is immutable. Sequence IDs can have gaps because other runs share the sequence.

The desktop admits up to 16 outstanding inference requests by default and runs one provider turn at once. The transaction checks duplicates before capacity. An excess new request returns 429 without leaving a run. Pending approvals have a ceiling of 32 and also count toward admission. The existing task deadline includes queue wait. A cancelled queued request never reaches the agent. Queued prompt text lives in the owned task until start, keeping later requests out of earlier model context. Its row and fingerprint survive a crash before start.

Cancellation first records `cancelling` on active inference, then signals the task. Python cancellation reaches lock acquisition, provider awaits, tool boundaries and retry sleeps. Progress callbacks check for cancellation or expiry after a late provider return. Bounded retrieval and commit threads join before the saved worker releases its slot. Temporary HTTP child sessions drain on exit. A provider can continue computing outside the application after its coroutine stops.

## File publication and restart

1. Preview authorized synthetic bytes and capture file identity, modification time and bytes. Return the before/after text and exact replacement difference. Bind the receipt to the paired session, workspace and operation.
2. Consume the receipt and recheck capability, owner, expiry, target and destination. Commit the transition to running with expected hashes and rename identity. A stored intent can authorize inspection only.
3. Stage complete UTF-8 bytes outside the document tree on the same volume. Revalidate before publication. Create refuses replacement. Edit uses filesystem replacement. Rename requires an unused destination. Read back the published bytes. For rename also verify the original path is gone and the destination has the expected identity.
4. Commit the verified outcome. If interrupted, recovery inspects the expected postcondition and records completed or uncertain. The proof concerns observable bytes and identity. An ambiguous result requires inspection.
5. On first open, queued work, pending authority, unfinished inference and incomplete cancellation become interrupted. Committed history and terminal events survive subsequent restarts. The optional rehearsal UUID reopens an app-created sandbox under the OS temp directory.

```mermaid
sequenceDiagram
    participant U as Paired owner
    participant A as Approval resolver
    participant D as SQLite
    participant F as Rehearsal filesystem
    U->>A: Approve displayed change and single-use receipt
    A->>D: Commit intent and running state
    A->>F: Revalidate, publish, verify bytes
    alt Process survives
        A->>D: Commit outcome
    else Process exits before outcome commit
        D->>F: Inspect state on next open
        F-->>D: Matching postcondition or insufficient evidence
    end
```

## Interview questions and engineering trade-offs

| Question | Answer using this application |
|---|---|
| What is idempotency? | Reusing one client UUID for the same saved prompt returns its run. A different UUID expresses a separate request. |
| Where is the race condition? | Two writers could both see an absent key. The immediate transaction and unique conversation/client index serialize admission. |
| Why a state machine? | A late callback cannot change cancelled to completed. The SQL trigger guards this even if the callback reaches storage. |
| Why a local queue? | A producer returns 202 while work waits on the agent lock. Finite admission applies backpressure before provider demand grows without bound. |
| What does asynchronous programming buy? | The browser can inspect or cancel work while inference waits on I/O. Short SQLite admission and event writes still occupy the local event loop. |
| How does cooperative cancellation differ from rollback? | Cancellation stops future owned work. A committed file operation needs reconciliation because published bytes can already be visible. |
| Why poll instead of using Server-Sent Events? | SSE streams records on an open response. Authenticated cursor polling reuses the bearer client and works after refresh. Either transport needs ordered durable events. |
| What do transactions protect? | Admission and state/event pairs commit atomically in SQLite. The filesystem has its own publication point. |
| Where is optimistic concurrency used? | A resource version recorded at preview must match at confirmation. The saved-answer commit similarly validates conversation revision and source bytes. |
| What are the delivery guarantees? | A retained client key admits at most one run. Event pages support at-least-once delivery when a consumer retries and advances by sequence. End-to-end exactly-once external effects require a corresponding guarantee from the external system. |
| What makes shutdown graceful? | Admission closes, the application cancels and joins managed tasks, then releases providers and the history lease. A crash takes the first-open recovery path. |
| How is fault tolerance tested? | A fixture process publishes a real file and exits before its outcome commit. Reopening twice resolves the intent and a retry returns its existing run. |

## Approval Center

The desktop reads approval decisions and execution outcomes separately. A file publication intent proves the resolver accepted the approval before dispatch. The durable run supplies the outcome, including an uncertain outcome after publication or restart. A consumed receipt that failed pre-dispatch validation has its own label. The owner can inspect the current target and request a new preview. Operation bodies and decision credentials remain ephemeral.

The Task Manager workspace view and Approval Center query the same leased SQLite database. Run sequence cursors page metadata without reading prompts. Assistant can link a new rehearsal action to the originating saved chat. Files can supply a relative target. Opening details, dismissing a dialog and switching applications only read or navigate. A lost decision acknowledgement leads to a receipt lookup. A browser reload requires pairing again, which invalidates outstanding session authority. [Acceptance evidence](docs/ui-audit/phase-7.09/README.md).

## Desktop execution monitoring

Assistant and Tasks share a watcher for the selected saved run in the current desktop. The watcher reads the durable receipt and advances an event sequence cursor. It suspends reads when the view is hidden, catches up on return, and stops once the terminal receipt and the final event page have been read. The desktop retains the latest 200 events in memory and shows how many earlier events it omitted. SQLite retains the run history under its existing retention policy.

Task history uses a conversation-scoped sequence cursor. A client request UUID identifies an accepted submission even if the acknowledgement was lost. Cancellation sends one explicit request and reads the stored outcome after reconnect. Reopening the workspace displays the outcome recorded by backend recovery. [Desktop verification](docs/ui-audit/phase-7.08/README.md).

See the [API contracts](API_REFERENCE.md), [database and rollback](DATABASE_DESIGN.md) and [verification evidence](RELIABILITY_EVALUATION.md).

## Desktop notification delivery

Execution continues to use the durable run state machine. The foreground paired health poll reads a bounded projection of the SQLite transition sequence. Approval acceptance, the file operation's outcome and answer evidence remain separate. A transient connector decision uses a bounded, pair-local sequence because it has no durable file intent. A notification has no capability to issue commands. The existing resource view performs any subsequent decision or cancellation after deliberate user input. [Projection, lifecycle and verification](docs/ui-audit/phase-7.12/README.md)

## Offline execution and shutdown qualification

The 8.04 capacity fixture admitted the existing serial provider workload and observed 300 completions, 12 injected failures, 72 cancellations and 24 overload rejections. The original 30-read orchestration p95 was 86.733 ms. The 40-cancellation ACK p95 was 17.346 ms. The backend/API optimization affects Files display projection. The execution queue, run identity, cancellation service and lifespan keep the ownership described above. A separate 1,000-cycle mixed backend closed all 180 SQLite connections, with zero jobs, active transactions or lease after shutdown. [Execution timings](docs/performance/phase-8.04/final-execution.json) · [Subprocess resource census](docs/performance/phase-8.06/mixed-processes.json)

## Integrated execution evidence

A fresh 120-admission workload observed 80 completions and 40 cancellations, with zero owned jobs after each batch and zero new asynchronous tasks after shutdown. The separate saturation fixture admitted bounded work, recorded 24 overload responses, and preserved injected failures. Completion hints shorten notification delay only while a watcher observes the event. [Execution](docs/performance/phase-8.10/execution.json) · [Capacity](docs/performance/phase-8.10/capacity.json) · [Delivery](docs/performance/phase-8.10/comparison.json)

## P09 restore disposition

The archived candidate gave restore its own request key, run and single-use receipt. Its final writer refused the guarded destination, and reconciliation recorded uncertain with the edited bytes intact. Check durable state after an acknowledgement loss. The released execution service has no restore command. [Phase 9 evidence](PHASE9_COMPLETION_REPORT.md)


## Independent rehearsal recovery finding

In the P09.03 scratch implementation, a committed SQLite intent and matching file identity and digest did not prove that the application's file transaction committed. A controlled independent editor produced the same postcondition after the backend died. The experimental restart path therefore reported uncertain. The retained execution service remains the Phase 8 implementation. [Independent review](PHASE9_INDEPENDENT_REVIEW.md) · [Windows experiment](docs/phase-9/phase-9.03/README.md)
