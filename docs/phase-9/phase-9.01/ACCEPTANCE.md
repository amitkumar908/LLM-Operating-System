# Phase 9.01 acceptance

Numbered scope recorded before candidate implementation.

01. Existing edit architecture reviewed.
02. Existing approval architecture reviewed.
03. Existing recovery behavior established.
04. Practical user problem documented.
05. Supported file operations defined.
06. Workspace restrictions documented.
07. Snapshot ownership defined.
08. Maximum snapshot size established.
09. Total storage ceiling established.
10. Retention period established.
11. Snapshot invalidation rules established.
12. Intervening modification policy established.
13. Single-use restoration policy established.
14. Crash recovery requirements established.
15. Original recovery workflow measured.
16. Practical benefit criteria established.
17. Performance budget established.
18. Security requirements documented.
19. Regression strategy documented.
20. Implementation and rollback plan completed.

## Additional master-plan gates

P09.01 requires a user task, baseline, success threshold and cost ceiling. P09.02 requires the smallest scoped experiment, a paired comparison on equivalent inputs and hardware, and a documented keep or defer decision. Disable an unsuccessful candidate and retire its data while preserving existing policy, storage and evaluation boundaries.

## Verified dispositions

20/20 passed. These gates qualify the experiment definition and baseline.

| ID | Result | Implementation or design | Test method | Observed result and limit | Evidence |
|---|---|---|---|---|---|
| 01 | Pass | actions.snapshot / apply_file | Trace the existing editor and exercise an approved replacement at three sizes. | Real existing-file UTF-8 edits succeeded inside the application-created rehearsal. | [Receipt](baseline.json) |
| 02 | Pass | actions.preview / resolve | Submit, confirm, and request the spent preview. | A second decision needs fresh authority; the spent preview returned 404 for all 11 inputs. | [Receipt](baseline.json) |
| 03 | Pass | run_store / Actions | Read terminal run and former approval. | Run history was available, the previous file body was unavailable. | [Receipt](baseline.json) |
| 04 | Pass | User task | Compare manual reconstruction with a backend-held before-image. | Independent original required for the existing recovery. | [Receipt](README.md) |
| 05 | Pass | Workspace / Action | Exercise 11 supported root-level regular UTF-8 files. | Create, rename, external integrations and redo are outside the restore experiment. | [Receipt](README.md) |
| 06 | Pass | create_app / Workspace | Inspect profile selection and guarded path resolution. | Only the application-created rehearsal can accept an edit; real documents stay read-only. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 07 | Pass | Sessions / lifecycle | Trace the owner, pinned workspace and original run. | Snapshot scoped to all three; re-pair and restart invalidate it. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 08 | Pass | actions.ACTION_LIMIT | Exercise the actual maximum and preserve the lower limit. | 32,768 bytes overrides the proposed 1 MiB ceiling. | [Receipt](baseline.json) |
| 09 | Pass | Reservation | Set payload and metadata limits before candidate timing. | 256 KiB and 32 entries, with explicit refusal when full. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 10 | Pass | Snapshot expiry | Specify monotonic deadlines and cleanup. | At most 30 minutes of authorization, shorter on owner/session/workspace end. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 11 | Pass | Invalidation | Specify successful supersession, expiry, revocation, shutdown and consumption. | Only the latest eligible edit can be a recovery target. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 12 | Pass | Conditional publication | Review the source version at request, approval and the last publication boundary. | Refuse newer bytes, file identity or changed owner; require exclusion through publication. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 13 | Pass | Receipt and snapshot | Separate authority for one undo from the previous edit. | Fresh approval; successful restoration consumes the snapshot; rejection keeps eligibility. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 14 | Pass | file_intent / run recovery | Specify interruption and restart tests. | Classify by actual bytes, no replay or resurrection. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 15 | Pass | Approval Center and authenticated API | Automate second edit with known bytes. | 11/11 exact through API, six browser controls including external text; CRLF paste normalized. Human time unmeasured. | [Receipt](README.md) |
| 16 | Pass | Practical value | Fix gates before building the candidate. | Require exact successful restoration, separate approval, discoverability and zero duplicate/unauthorized effects. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 17 | Pass | Performance budget | Use measured 28.55–31.40 ms approval p95 for the three sizes. | Allow +10 ms p95 per protected approval and 150 ms automated workflow p95. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 18 | Pass | Privacy and permissions | Review storage alternatives and boundaries. | Choose process memory and owner scope; exclude snapshot originals from general responses and SQLite. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 19 | Pass | Verification | Define target tests including old permissions, builds, browser, crash and frozen results. | Repeat applicable tests on the retained product. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
| 20 | Pass | Experiment isolation | Define promotion and rollback boundary. | Use disposable candidate checkout; keep evidence and discard unsuccessful runtime changes. | [Receipt](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) |
