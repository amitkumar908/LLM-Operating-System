# Phase 9.02 acceptance

Numbered scope recorded before candidate implementation.

01. Eligible approved edit creates a valid snapshot.
02. Rejected edit produces no unintended snapshot.
03. Failed edit cannot claim successful undo availability.
04. Unsupported operation is handled correctly.
05. Maximum snapshot size is enforced.
06. Aggregate storage ceiling is enforced.
07. Correct owner association is preserved.
08. Correct workspace association is preserved.
09. Correct file association is preserved.
10. Original operation association is preserved.
11. Short English text restores exactly.
12. Hindi content restores exactly.
13. Hinglish content restores exactly.
14. Unicode content restores exactly.
15. Emoji content restores exactly.
16. Markdown content restores exactly.
17. LF line endings restore exactly.
18. CRLF line endings restore exactly.
19. Supported empty content restores exactly.
20. Supported near-limit documents restore exactly.
21. Undo requires explicit user initiation.
22. Undo requires independent approval.
23. Preview does not modify the file.
24. Rejection preserves current file contents.
25. Expired approval is refused.
26. Expired snapshot is refused.
27. Revoked owner is refused.
28. New owner cannot reuse a previous owner's approval.
29. Cross-workspace restoration is refused.
30. Real document workspace remains read-only.
31. Intervening content change blocks restoration.
32. Deleted source blocks restoration.
33. Renamed source is handled safely.
34. Replaced source is handled safely.
35. Superseded snapshot cannot restore older content.
36. Concurrent confirmations cause at most one file effect.
37. Repeated matching requests remain idempotent.
38. Double-click behavior is safe.
39. Lost acknowledgement is recoverable.
40. Late responses preserve correct final state.
41. Snapshot-storage failure is handled correctly.
42. File publication failure is handled correctly.
43. Database transaction failure is handled correctly.
44. Interrupted restoration recovers consistently.
45. Successful restoration consumes the snapshot.
46. Consumed snapshots cannot be reused.
47. Expired snapshots are cleaned up.
48. Workspace shutdown cleans up snapshots.
49. Repeated edits preserve bounded resource usage.
50. Session handover preserves authorization boundaries.
51. File Explorer displays current contents.
52. Approval Center displays accurate restoration details.
53. Task Manager displays the correct operation outcome.
54. Notification Center reports restoration exactly once.
55. Document indexing remains consistent.
56. Citation validity is rechecked.
57. Keyboard navigation works.
58. Responsive layouts remain usable.
59. Existing performance improvements are preserved.
60. Complete applicable regression verification passes.

## Additional master-plan gates

P09.01 requires a user task, baseline, success threshold and cost ceiling. P09.02 requires the smallest scoped experiment, a paired comparison on equivalent inputs and hardware, and a documented keep or defer decision. Disable an unsuccessful candidate and retire its data while preserving existing policy, storage and evaluation boundaries.

## Verified dispositions

41/60 passed at the scope recorded below. Ten exact-restoration checks failed. Nine additional gates were not fully demonstrated. Checks 59 and 60 concern the final retained application. A blocked successful path receives no credit even when its refusal behavior was safe. The failed mandatory restoration requirement rejects the candidate.

| ID | Result | Implementation | Test method | Observed result and limit | Evidence |
|---|---|---|---|---|---|
| 01 | Pass | reversible.Snapshots.prepare; actions.resolve | Inspect capture via paired preview at all 11 fixture sizes/types. | Correct originals and source run IDs in preview; valid capture alone cannot publish a restore. | [Receipt](trial.json) |
| 02 | Pass | actions.resolve | Reject the original protected edit. | No file change and empty snapshot store. | [Receipt](boundaries.json) |
| 03 | Pass | actions.resolve; file_runs.apply | Fail reservation, intent insert and file publisher. | All three left original bytes intact and no new available snapshot. | [Receipt](boundaries.json) |
| 04 | Pass | Action.arguments and profile policy | Submit restore fields on create and attempt restore in ordinary workspace. | Invalid fields 422; read-only profile 403. | [Receipt](boundaries.json) |
| 05 | Pass | actions.ACTION_LIMIT | Exercise 32,768 and 32,769 bytes. | Limit-size capture and preview accepted; over-limit proposal refused (422). | [Receipt](trial.json) |
| 06 | Pass | Snapshots.prepare | Fill eight maximum-size records, then fill 32 empty records. | 256 KiB payload and 32 metadata entries enforced; further protected edits refused (409). | [Receipt](trial.json) |
| 07 | Pass | Sessions and Memento.owner | Replace the paired owner before deciding. | Old bearer 401; prior receipt refused by new owner. | [Receipt](trial.json) |
| 08 | Pass | Memento.workspace; Workspace.pin | Submit restore run from another live rehearsal with the same filename and bytes. | Second application refused (409). | [Receipt](boundaries.json) |
| 09 | Pass | Snapshots.require | Use another target name and replace the same-named file by a new file of identical bytes. | Wrong target refused; same-byte replacement refused (409). | [Receipt](boundaries.json) |
| 10 | Pass | Memento.run and preview.original_run | Match each preview against its original edit receipt. | 11 source-run associations verified. | [Receipt](trial.json) |
| 11 | Fail | guard; apply_file; file_runs.apply | Confirm restore and compare actual bytes for short English input. | Exact preview; HTTP 403, recorded uncertain, edited bytes remained. Original was not restored. | [Receipt](trial.json) |
| 12 | Fail | guard; apply_file; file_runs.apply | Confirm restore and compare actual bytes for Hindi input. | Exact preview; HTTP 403, recorded uncertain, edited bytes remained. Original was not restored. | [Receipt](trial.json) |
| 13 | Fail | guard; apply_file; file_runs.apply | Confirm restore and compare actual bytes for Hinglish input. | Exact preview; HTTP 403, recorded uncertain, edited bytes remained. Original was not restored. | [Receipt](trial.json) |
| 14 | Fail | guard; apply_file; file_runs.apply | Confirm restore and compare actual bytes for Unicode input. | Exact preview; HTTP 403, recorded uncertain, edited bytes remained. Original was not restored. | [Receipt](trial.json) |
| 15 | Fail | guard; apply_file; file_runs.apply | Confirm restore and compare actual bytes for emoji input. | Exact preview; HTTP 403, recorded uncertain, edited bytes remained. Original was not restored. | [Receipt](trial.json) |
| 16 | Fail | guard; apply_file; file_runs.apply | Confirm restore and compare actual bytes for Markdown input. | Exact preview; HTTP 403, recorded uncertain, edited bytes remained. Original was not restored. | [Receipt](trial.json) |
| 17 | Fail | guard; apply_file; file_runs.apply | Confirm restore and compare actual bytes for LF input. | Exact preview; HTTP 403, recorded uncertain, edited bytes remained. Original was not restored. | [Receipt](trial.json) |
| 18 | Fail | guard; apply_file; file_runs.apply | Confirm restore and compare actual bytes for CRLF input. | Exact preview; HTTP 403, recorded uncertain, edited bytes remained. Original was not restored. | [Receipt](trial.json) |
| 19 | Fail | guard; apply_file; file_runs.apply | Confirm restore and compare actual bytes for empty input. | Exact preview; HTTP 403, recorded uncertain, edited bytes remained. Original was not restored. | [Receipt](trial.json) |
| 20 | Fail | guard; apply_file; file_runs.apply | Confirm restore and compare actual bytes for 32,768-byte input. | Exact preview; HTTP 403, recorded uncertain, edited bytes remained. Original was not restored. | [Receipt](trial.json) |
| 21 | Pass | Actions.requestUndo; actions.preview | Observe checkout after edit and after opening/dismissing the explicit action. | No automatic restoration. Separate request created a pending run. | [Receipt](browser-candidate.json) |
| 22 | Pass | Receipt; actions.resolve | Submit the original edit receipt for the undo run. | Refused 409; only a distinct confirmation can reach the restore publisher. | [Receipt](retries.json) |
| 23 | Pass | actions.show | Reread preview twice and compare file bytes. | Reads and UI close preserved the edited file. | [Receipt](boundaries.json) |
| 24 | Pass | actions.resolve / reject | Reject from the API and native dialog. | Edited file and available snapshot remained. | [Receipt](trial.json) |
| 25 | Pass | Pending.expires | Expire the specific pending receipt, then confirm. | Expired approval returned 410. | [Receipt](trial.json) |
| 26 | Pass | Snapshots.expire and require | Expire a memento while its approval is still pending. | Confirmation returned 409 and removed expired record. | [Receipt](trial.json) |
| 27 | Pass | require_owner | Pair a replacement session, then try the former bearer. | Old owner received 401. | [Receipt](trial.json) |
| 28 | Pass | security.pair | Try the former owner's pending receipt using the newly paired client. | 409; no prior snapshot in the new session. | [Receipt](trial.json) |
| 29 | Pass | Workspace-bound store | Try the original run against another synthetic workspace. | Identical target name and bytes did not grant authority (409). | [Receipt](boundaries.json) |
| 30 | Pass | FILE_EDIT policy | Attempt restore in ordinary read-only profile. | 403; the retained deployment adds no write route. | [Receipt](trial.json) |
| 31 | Pass | Snapshots.require; snapshot | Write a newer version after preview and confirm. | 409; newer bytes preserved. | [Receipt](trial.json) |
| 32 | Pass | Workspace.path | Delete target before confirmation. | 404 and no recreation. | [Receipt](trial.json) |
| 33 | Pass | Workspace.path | Rename target before confirmation. | 404; original name was not recreated. | [Receipt](trial.json) |
| 34 | Pass | revision; edited digest | Replace file with a separate file containing identical bytes. | Identity mismatch returned 409. | [Receipt](trial.json) |
| 35 | Pass | Snapshots.forget_path | Complete a second protected edit and submit older source run. | Earlier record removed; older request returned 409. | [Receipt](trial.json) |
| 36 | Not demonstrated | actions.resolve | Issue concurrent confirmations and inspect actual bytes. | 403 and 409; zero effects. At-most-one successful publication was untestable. | [Receipt](trial.json) |
| 37 | Pass | run_store.admit; existing request key | Retry matching submissions before decision and after acknowledgement loss. | Same run and receipt while pending, same terminal status after refusal. | [Receipt](retries.json) |
| 38 | Not demonstrated | Actions lock; consume receipt | Simulate double confirmation against one receipt. | Refusal was safe and one decision consumed. No successful double-click path was available. | [Receipt](trial.json) |
| 39 | Pass | Durable run identity | Discard submit/confirm responses, resubmit or read the run. | Recovered same pending run and genuine uncertain outcome. Acknowledgement of a successful restore was unreachable. | [Receipt](retries.json) |
| 40 | Not demonstrated | Approval Center and task projection | Check displayed terminal refusal and replayed receipt. | No successful restore or delayed old response after a newer successful terminal state was demonstrated. | [Receipt](browser-candidate.json) |
| 41 | Pass | Snapshots.prepare | Inject reservation failure before publication. | 503; no changed bytes or undo availability. | [Receipt](boundaries.json) |
| 42 | Pass | file_runs.apply | Inject original edit publication failure and observe real guarded restore refusal. | No false success. Failed protected edit advertised no new snapshot. | [Receipt](boundaries.json) |
| 43 | Pass | file_intent transaction | Abort SQLite intent insert and inspect the file and store. | 503, original bytes intact, no advertised snapshot. This covers the pre-effect database failure. | [Receipt](boundaries.json) |
| 44 | Not demonstrated | run_store.recover | Kill pending restore and kill after committed restore intent; reopen twice. | Bytes, status and integrity matched. Successful post-restore/pre-consumption crash boundary unreachable. | [Receipt](recovery.json) |
| 45 | Not demonstrated | post-publication consumption | Inspect store after each confirmation attempt. | Snapshot remained after refusal. The success branch did not run. | [Receipt](trial.json) |
| 46 | Not demonstrated | Snapshots.forget_path | Retry expired, superseded and spent approvals. | Those refusals cannot establish behavior after actual successful snapshot consumption. | [Receipt](trial.json) |
| 47 | Pass | expire_authority; Snapshots.expire | Advance memento clock and run the real expiry loop without further requests. | Passive sweep removed the record. Access enforced the deadline immediately; physical residency can extend to the next sweep. | [Receipt](retries.json) |
| 48 | Pass | lifespan cleanup | Close app and separately reopen after hard process death. | Empty snapshot store after shutdown and on both restart passes. | [Receipt](recovery.json) |
| 49 | Pass | bounded store | Repeated protected edits, eight full-size records, 32 empty records. | Payload and entry bounds held; superseded original disappeared. | [Receipt](trial.json) |
| 50 | Pass | session revocation | Re-pair with a pending approval and try both clients. | 401/409; old authority invalidated and bytes preserved. | [Receipt](trial.json) |
| 51 | Pass | Files viewer | Open actual file after refused restore on desktop and narrow viewport. | Both previews showed edited contents, matching disk. | [Receipt](browser-candidate.json) |
| 52 | Pass | Actions dialog | Inspect native dialog and compare API response with 11 originals. | Correct operation, target and original bytes shown; closing and rejecting were harmless. | [Receipt](trial.json) |
| 53 | Pass | Task Manager | Navigate from approval to related task after failed restore. | Both viewport runs displayed the recorded uncertain status. | [Receipt](browser-candidate.json) |
| 54 | Not demonstrated | desktop_notices.page | Check actual authoritative feed and displayed terminal notice. | One uncertain notice; a successful restoration notice could not be qualified. | [Receipt](retries.json) |
| 55 | Not demonstrated | retrieval.refresh and search | Index, edit, reject stale evidence, explicitly reindex, manually return original. | Edited and manually recovered content were consistent. No successfully restored document could be indexed. | [Receipt](boundaries.json) |
| 56 | Not demonstrated | retrieval.lookup | Resolve citations before/after edit and manual exact-byte recovery. | Stale reference returned 404; current version resolved. Successful undo/revalidation remained unreachable. | [Receipt](boundaries.json) |
| 57 | Pass | Dialog; requestUndo | Focus recovery action, press Enter and Escape, check restored focus. | Both recorded viewport runs passed. | [Receipt](browser-candidate.json) |
| 58 | Pass | Approval Center | Measure real native dialog width/overflow at 390 and 1280 px. | Candidate dialog fit at both widths; unrelated retained layouts verified separately. | [Receipt](browser-candidate.json) |
| 59 | Pass | retained Phase 8 application | Compare product source, 20 emitted files, frozen requests, and local execution gate. | Final product retained the Phase 8 implementation. Candidate cost measurements are separate. | [Receipt](regression.json) |
| 60 | Pass | retained application regression | Run baseline backend, frontend, permissions, storage, crash, browsers, journeys, evaluations and installed packages. | Applies to the retained product; it does not qualify the rejected feature. | [Receipt](regression.json) |
