# Phase 9 reversible rehearsal edits

## User task and baseline

A user approves replacing a draft and later wants the previous draft back. The server currently consumes the preview before dispatch. Task history identifies the edit and its result. It does not supply the previous text. Reconstructing the original requires independent knowledge, another edit proposal and one further approval. The original approval is spent. Ordinary selected workspaces are read-only. The experiment covers root-level, single-link regular UTF-8 files eligible for a rehearsal edit, including an empty file.

The starting revision on clean main was `58e170df75b9c87d566abb72ff125f028fbf6b52`. The baseline made real authenticated requests in an application-created temporary workspace. All 11 original byte sequences could be restored via a second edit when the fixture supplied the original; all consumed preview endpoints were unavailable. Across 20 measured pairs per size, approval p95 was 28.60, 28.55 and 31.40 ms for short, 8,400-byte and 32,768-byte originals. The automation excludes reading, typing and human decision time. [Raw baseline](docs/phase-9/phase-9.01/baseline.json)

## Design and fixed limits

Use one in-memory memento per eligible file and explicit owner request. Bind it to the paired owner, pinned workspace, filename, original run, before-image and expected edited file identity and bytes. Read via the workspace boundary. The stricter existing limit is 32,768 bytes per text. Reserve at most 256 KiB of original payload and up to 32 entries per application instance, admitting eight maximum-size files. Count zero-byte snapshots toward the entry limit. Refuse an opt-in edit when reservation would exceed either limit, before publication. Expire after 30 minutes; reject expired records immediately. Remove prior versions after successful supersession. A rejected restore may be requested again while eligible. A successful restore consumes its sole snapshot. A no-op, failed edit or unrelated action should never advertise new protection.

The owner can inspect the proposed action, target, source run, current and proposed text, expiry and consequence in the Approval Center. The proposed contract adds a protected edit option and a restore action referencing the original run. A fresh 120-second receipt and a distinct durable request identity authorize the restoration. Keep contents out of SQLite, general notifications, logs and browser storage. Reuse the approval and execution state machines, recent-event feed, session revocation, and normal expiry sweep. Restart discards snapshots even for restartable rehearsals. Page refresh may require pairing again and losing old authority. The OS and Python manage physical memory reuse.

## Publication and failure policy

SQLite records intent before the effect. The existing writer flushes a temporary file on the same volume, validates again and replaces the destination. Recovery inspects the actual postcondition and never dispatches an interrupted edit again. Restore must also exclude a conflicting save across the final identity check and publication. Test the existing Windows protected read handle across the final replacement, including ordinary authorized file changes and actual writable sharing behavior. A sharing error must leave the current document untouched. Test alternative publication semantics before giving the UI an enabled action. Holding only an application lock cannot establish exclusion of outside writers.

The first candidate gate is filesystem publication. Pass means that an uncontended approved restore succeeds, a separately saved newer version survives, and a failed or interrupted publish leaves a recoverable complete document. Then integrate authenticated discovery, browser review, single-use execution, consumption, and the existing lifecycle hooks. A failed mandatory gate rejects that candidate. Preserve executable evidence and run the applicable regression set on the final product. Shipping a partial control would promise a recovery path the user cannot use.

## Budgets and decision

- Require exact restoration for every eligible successful case, including UTF-8, CRLF, LF, empty and near-limit; zero lost updates, unauthorized writes, duplicate effects, automatic replay or silent loss of a newer file.
- Compare 20 alternating samples per arm and size after warm-up. Allow at most 10 ms additional protected-edit approval p95 and at most 10 ms additional restore approval p95 over a second manual edit on the same fixture. This allows roughly one third of the measured 29–31 ms approval p95 for protection. Cap end-to-end machine processing at 150 ms p95; exclude decision time. Report CPU, process memory, snapshot storage, database size, events and cleanup separately.
- Eliminate reconstructing the original while preserving explicit independent confirmation. Qualify keyboard, layout, rejection, acknowledgement loss, double submission, session replacement, process death and frozen citation checks before retention.
- Reuse Phase 5 storage isolation, Phase 6 execution recovery and Phase 8 performance/evaluation suites. Do not alter an original acceptance budget to fit a candidate. The master plan permits a recorded defer or rejection. [Original requirements](PROJECT_MASTER_PLAN.md) · [P09.01 checklist](docs/phase-9/phase-9.01/ACCEPTANCE.md) · [P09.02 checklist](docs/phase-9/phase-9.02/ACCEPTANCE.md)

## Rollback and qualification

Keep the experiment isolated from personal workspaces, model providers and the real database. If retained, disable new protected requests first, invalidate pending restore approvals and clear the ephemeral store on shutdown. No snapshot migration should be necessary. If rejected before rollout, keep the Phase 8 production tree and preserve the candidate source with measurements. Verify final builds, backend and desktop suites, permission and recovery groups, grounding, both journey modes, accessibility, packaging, static analysis and Git whitespace. Phase 10 remains separate.


## P09.03 disposition

The additional authorized experiment tested a single transaction-backed candidate after reproducing WinError 5. The owner, workspace, time, capacity and latency budgets stayed in force. The independent storage review rejects this implementation despite 11 exact-byte restores. The experiment is closed. No additional publication design is authorized by this extension. [Independent review](PHASE9_INDEPENDENT_REVIEW.md) · [Windows experiment](docs/phase-9/phase-9.03/README.md)
