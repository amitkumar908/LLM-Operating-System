# Reversible rehearsal actions · experiment architecture

**Disposition.** The product continues to support approved create, edit and rename in its rehearsal profile. The optional undo candidate was built and tested in a separate Phase 8 source copy. Its strict Windows observation handle prevented the final replacement even with no other writer. The candidate is archived as an experiment. [Source differences](docs/phase-9/phase-9.02/candidate.diff) · [Observed outcomes](docs/phase-9/phase-9.02/trial.json)

## 1. Reversible edit architecture

```mermaid
flowchart LR
    UI[Approval Center] -->|paired local request| A[Existing action service]
    A --> P[Permission check and one-use receipt]
    P --> R[Existing rehearsal execution]
    R --> M[Bounded process memory]
    R --> D[SQLite intent and run events]
    R --> W[Pinned workspace writer]
    D --> T[Task Manager]
    D --> N[Notification Center]
```

The candidate used two optional fields on the existing action request. An edit with `protect=true` reserved its before-image when confirmed. An action with `operation=restore`, the same target and `undo_of` equal to the original run ID requested a fresh approval. Both went through authenticated `POST /actions`, preview retrieval, and `POST /actions/{run}/approve` or `reject`. The temporary Approval Center discovered eligible records through the existing permissions refresh. It displayed target, run and expiry, and used the native approval dialog. No new model tool, request-identity service, database schema or background timer was introduced.

## 2. Snapshot lifecycle

```mermaid
stateDiagram-v2
    [*] --> Reserved: confirm protected edit / capacity OK
    Reserved --> Available: publication and byte check succeed
    Reserved --> Discarded: failure or session end
    Available --> Awaiting: owner requests undo
    Awaiting --> Available: reject / still eligible
    Awaiting --> Refused: version or permission changed
    Awaiting --> Uncertain: Windows publication refused
    Awaiting --> Consumed: intended successful restore
    Available --> Discarded: expiry / replacement / shutdown
    Uncertain --> Discarded: expiry / session end
```

The original run ID is an opaque locator. Authorization requires the current paired owner and the same workspace object and filename. A record holds the exact original bytes, original and edited content digests, post-edit file identity, and monotonic creation and expiry times. Path comparison accounts for Windows case folding during supersession. A server reservation precedes the file effect. The record becomes discoverable only after verified completion. The consumption transition was unreachable on this host.

## 3. Undo approval sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as Approval Center
    participant API as Action service
    participant DB as SQLite
    participant FS as Rehearsal file
    User->>UI: Request undo for original edit
    UI->>API: Submit restoration with request key
    API->>DB: Admit separate run and record pending approval
    API->>FS: Validate current file identity and bytes
    API-->>UI: Exact preview and one-use receipt
    User->>UI: Approve
    UI->>API: Confirm restore receipt
    API->>DB: Record accepted intent
    API->>FS: Revalidate and try guarded replacement
    FS-->>API: Replacement refused on Windows
    API->>DB: Reconcile actual bytes and record uncertain
    API-->>UI: Error plus retrievable final run status
```

Closing the dialog left the proposal pending. Rejection left the file intact and the snapshot eligible. A repeated submission with the same UUID recovered the same run. A lost confirmation acknowledgement could be reconciled by reading that run. Retrying its spent receipt returned 409. The original edit receipt could not confirm the restore.

## 4. Conflict detection

```mermaid
flowchart TD
    U[Request or approve] --> O{Owner and workspace match?}
    O -->|no| X[Refuse]
    O -->|yes| V{Same target identity, revision, bytes and deadline?}
    V -->|no| X
    V -->|yes| G[Open protected read handle and verify actual file]
    G --> P[Stage and flush replacement]
    P --> C{Existing publisher can replace guarded name?}
    C -->|no on tested host| F[Inspect bytes and durable outcome]
    C -->|would require compatible primitive| S[Verify original bytes before consumption]
```

An intervening save, rename, deletion, or same-byte replacement was refused. The checks bind the expected post-edit bytes, device, inode, size, write time and mode. These checks alone cannot prove that an in-place file never temporarily changed and returned to the same observable identity, metadata and bytes. The final handle matters because another independently authorized application need not take the server's lock.

The existing Windows read guard denied the ordinary same-volume replacement with WinError 5. A separate synthetic test allowed delete sharing: direct replacement was still denied on this machine, while a normal rename away followed by a different file taking the original name succeeded with the read handle still open. A no-overwrite link preserved the existing destination but could not restore it. Parking the target before publication exposed a missing filename between steps. Closing the guard earlier would leave a check-to-publication interval. These observations qualify these particular designs; other storage and publication protocols would need their own experiment.

## 5. Crash recovery

```mermaid
flowchart LR
    Start[Restart synthetic rehearsal] --> Clear[Fresh owner and empty snapshot store]
    Clear --> Intent{Committed file intent?}
    Intent -->|pending without intent| Interrupted[Interrupted; no authority]
    Intent -->|yes| Read[Read current file]
    Read -->|approved postcondition matches| Completed[Record completed]
    Read -->|missing or different| Uncertain[Record uncertain]
    Completed --> Stop[Return recorded outcome on retry]
    Uncertain --> Stop
```

SQLite and the filesystem have distinct commit boundaries. In five process-death fixtures the test reopened the same restartable rehearsal twice, verified actual bytes, SQLite integrity, event counts and refusal of old approval authority. A killed protected edit after publication could recover as completed while its in-memory recovery option disappeared. An interrupted restore after intent preserved the edited file and recovered as uncertain. A crash after successful restore publication could not be qualified. [Process-death receipts](docs/phase-9/phase-9.02/recovery.json)

## 6. Cleanup and data ownership

```mermaid
flowchart TD
    Store[Owner-scoped memory store] --> Clock[Lazy check and existing 15 s expiry sweep]
    Store --> Pair[New pairing or session expiry]
    Store --> Shutdown[Application shutdown]
    Store --> New[New successful edit of same file]
    Clock --> Drop[Release matching byte references]
    Pair --> Drop
    Shutdown --> Drop
    New --> Drop
```

The byte ceiling is 256 KiB, the entry ceiling is 32 and the existing per-file ceiling is 32 KiB. A full store refuses a new protected edit before writing; it does not silently evict another file. Expiry is enforced on access. A record that receives no requests may remain in RAM until the next 15-second sweep, plus scheduling delay. Exact physical removal at the deadline was not established. Rejection permits a new reviewed attempt until expiry or replacement. A same-session UI navigation can rediscover the record. Refresh that requires a new pairing, owner revocation, shutdown and restart end its authority. Ordinary rehearsal shutdown also removes the temporary workspace. A named restartable rehearsal can retain its documents and durable history while all mementos disappear.

Unprotected disk snapshots and snapshot columns in SQLite would extend sensitive-data retention, including backups or SQLite side files. Current-user protected storage would still need key availability, cleanup, capacity and recovery logic. Memory fit the short rehearsal lifetime. Logical deletion releases references; process memory, paging and filesystem cleanup do not establish forensic erasure. Explicitly authorized preview content reaches the browser transiently. The synthetic disclosure probe checked the SQLite dump and five general responses, including notifications and audit. [Disclosure and retry tests](docs/phase-9/phase-9.02/retries.json)

## Interview and design notes

| Interview question | Project-grounded answer |
|---|---|
| What is a Command? | A request describes an operation separately from carrying it out. The existing action object names the target and operation. A restore command also identifies the earlier edit. Execution follows a fresh human decision. |
| What is a Memento? | A memento saves the state needed to reverse a change. Here that state is exact UTF-8 bytes, including line endings, accompanied by identity, ownership and expiry. A summary or rendered textarea cannot reproduce every byte sequence. |
| How does undo differ from redo? | Undo would restore A after an authorized A-to-B change. Redo would need its own retained B, version check and authority. The proposed single-use operation has no redo stack. |
| How does optimistic concurrency work? | Remember which B the user reviewed, then compare it with the actual target at confirmation. If the file is now C, refuse. An unchanged digest is insufficient when the pathname refers to a replacement file. |
| What are a race and a lost update? | Two correct operations can interleave between checking a filename and replacing it. If a later save of C is covered by restoration of A, the newer update is lost. The sharing and rename fixtures show why checking earlier is insufficient. |
| Why use atomic file replacement? | The existing writer flushes a complete staging file and replaces the target so ordinary readers see complete content. Parking the old file first creates an observable missing-name interval. Atomic visibility alone does not validate the target's expected identity. |
| What does a database transaction guarantee here? | The run transition and intent can commit together in SQLite. A filesystem rename has a separate outcome. Restart must inspect the file rather than deducing success from a committed intent. |
| How do retries become idempotent? | The existing durable request key and payload fingerprint identify the same logical submission. A one-use receipt gates the effect. A retry retrieves recorded state even if a response was lost. |
| What is the state machine for recovery? | A proposal can be pending, accepted, rejected, failed, completed or uncertain. An interrupted pending action has no fresh authority. Evidence from actual bytes distinguishes confirmed completion from uncertainty. |
| Where does the human remain in control? | The user selects a rehearsal edit, sees its exact consequences, and later must separately request and approve restoration. An AI reply, an old receipt or closing a dialog supplies no new approval. |
| What belongs in an audit trail? | Run identity, operation, decision, times and terminal status allow diagnosis. The content of a memento is unnecessary for that trail. An uncertain result should remain visible across reconnect. |
| How do you bound resource ownership? | One server instance and its current owner control the store. Enforce byte and entry limits, monotonic expiry and explicit invalidation. Empty files still consume metadata and therefore count toward the entry limit. |
| Where does separation of concerns help? | The workspace resolver validates access, the store owns retention, the service consumes authority and records intent, and the UI presents the decision. This is the single-responsibility principle applied at existing boundaries. A new framework would add no safety guarantee. |
| How would this scale? | First qualify conditional publication and crash behavior on the intended filesystem. Multiple processes or users would additionally need durable ownership, quotas and coordinated version checks. Retaining many versions would change the privacy and recovery problem. |
| What was the practical engineering outcome? | The browser reduced the attempted interaction from six controls to two, and exact previews worked. The mandatory restore operation failed. The measurements justify preserving the experiment and keeping the control out of the product. |


## P09.03 transaction trial

The experimental writer checked the version and saved through one transacted handle. Windows controlled visibility at commit. Reconciliation after a lost acknowledgement could not attribute identical bytes to the application, so the corrected restart path records uncertain and never replays. NTFS persists overwrite rollback data independently of the in-memory memento. This design is archived for reproduction only. [Independent review](PHASE9_INDEPENDENT_REVIEW.md) · [Windows experiment](docs/phase-9/phase-9.03/README.md)
