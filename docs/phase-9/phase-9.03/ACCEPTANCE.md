# P09.03 acceptance

Recorded before the feasibility trial. The original 9.01 and 9.02 ledgers retain their original results. Run the Windows probe before application integration. Success requires exact bytes, independent approval, atomic publication, protection against independent writers and restart correctness. Preserve the original 10 ms protected-edit p95 budget and snapshot limits. An unqualified candidate stays outside production.

01. Original Windows failure independently reproduced.
02. Exact failing operation identified.
03. Windows error code recorded.
04. Handle and sharing semantics documented.
05. Alternative restoration designs evaluated.
06. Minimal isolated restoration test created.
07. Exact-byte restoration demonstrated.
08. Independent-editor conflict behavior demonstrated.
09. Resource cleanup demonstrated.
10. Candidate selection justified.
11. All 11 original document cases exercised.
12. Exact original bytes restored for eligible documents.
13. Unicode contents preserved.
14. Hindi and Hinglish contents preserved.
15. CRLF line endings preserved.
16. LF line endings preserved.
17. Supported empty contents restored.
18. Near-limit document restoration verified.
19. Identical-content behavior verified.
20. Actual filesystem contents independently inspected.
21. Independent restore approval required.
22. Rejected approval preserves current file.
23. Expired approval refused.
24. Expired snapshot refused.
25. Revoked owner refused.
26. Cross-workspace requests refused.
27. Intervening file modification protected.
28. Replacement-style external save protected.
29. Concurrent confirmations produce at most one effect.
30. Consumed restoration cannot be repeated.
31. Interrupted snapshot preparation handled.
32. Interrupted publication handled.
33. Interrupted database update handled.
34. Recovery after process termination verified.
35. Repeated restart remains consistent.
36. Storage ceiling enforced.
37. Snapshot record ceiling enforced.
38. Retention limit enforced.
39. Workspace shutdown cleanup verified.
40. No unintended sensitive-data persistence.
41. File Explorer workflow verified.
42. Approval Center workflow verified.
43. Task Manager reports actual outcome.
44. Notifications delivered exactly once.
45. Citation consistency verified.
46. Previous performance budget preserved.
47. Complete original Phase 9.02 checklist reassessed.
48. Applicable regression suites passed.
49. Independent engineering review completed.
50. Final retention decision justified.

## Verification ledger

47 of 50 passed, two were partially demonstrated (36 and 38), and one failed (40). Rejection follows the mandatory storage gate. App-managed capacity and authorization deadlines were verified. The operating system manages the separate rollback copy. Checks on the final retained product are identified explicitly.

| ID | Requirement | Result | Observation | Source |
|---|---|---|---|---|
| 01 | Original Windows failure independently reproduced. | Pass | Same live read guard as the archived writer, strict Path.replace refused. | [Evidence](feasibility.json) |
| 02 | Exact failing operation identified. | Pass | Path.replace and direct MoveFileExW failed at the destination-name change. | [Evidence](feasibility.json) |
| 03 | Windows error code recorded. | Pass | 5 for Python and MoveFileExW, 32 for ReplaceFileW under strict sharing. | [Evidence](feasibility.json) |
| 04 | Handle and sharing semantics documented. | Pass | Read, write and delete-sharing combinations and separate editor opens compared. | [Evidence](feasibility.json) |
| 05 | Alternative restoration designs evaluated. | Pass | Six publication paths compared, including hybrid and absent-file crash witnesses. | [Evidence](alternatives.json) |
| 06 | Minimal isolated restoration test created. | Pass | Disposable A → B → A test with independent reads and saved versions. | [Evidence](feasibility.json) |
| 07 | Exact-byte restoration demonstrated. | Pass | Standalone transaction returned the original bytes for every fixture. | [Evidence](feasibility.json) |
| 08 | Independent-editor conflict behavior demonstrated. | Pass | Both editor styles exercised before, during and after publication. | [Evidence](review.json) |
| 09 | Resource cleanup demonstrated. | Pass | Temporary root removed, no staging files left, and handles released on each error path tested. | [Evidence](feasibility.json) |
| 10 | Candidate selection justified. | Pass | Transaction selected for the isolated application and rejected for system-managed undo storage. | [Evidence](README.md) |
| 11 | All 11 original document cases exercised. | Pass | Final candidate confirmed all eleven original fixture documents through the application. | [Evidence](eligible.json) |
| 12 | Exact original bytes restored for eligible documents. | Pass | Contents independently reread after an approved restore, status completed, source consumed. | [Evidence](eligible.json) |
| 13 | Unicode contents preserved. | Pass | Combining characters, CJK and emoji matched original bytes. | [Evidence](eligible.json) |
| 14 | Hindi and Hinglish contents preserved. | Pass | Hindi and Hinglish inputs matched their respective originals. | [Evidence](eligible.json) |
| 15 | CRLF line endings preserved. | Pass | CRLF bytes verified on disk in API and browser workflows. | [Evidence](browser-candidate.json) |
| 16 | LF line endings preserved. | Pass | LF fixture round-tripped without conversion. | [Evidence](eligible.json) |
| 17 | Supported empty contents restored. | Pass | Empty original restored to zero bytes. | [Evidence](eligible.json) |
| 18 | Near-limit document restoration verified. | Pass | The 32,768-byte original matched exactly. | [Evidence](eligible.json) |
| 19 | Identical-content behavior verified. | Pass | Protected no-op refused, identical-content replacement with a different identity refused. | [Evidence](trial.json) |
| 20 | Actual filesystem contents independently inspected. | Pass | Disk equality and SHA-256 recorded for every successful final case. | [Evidence](eligible.json) |
| 21 | Independent restore approval required. | Pass | Restore required a fresh approval. Wrong edit receipt refused. | [Evidence](review.json) |
| 22 | Rejected approval preserves current file. | Pass | Browser Escape and explicit rejection preserved the edited file. | [Evidence](browser-candidate.json) |
| 23 | Expired approval refused. | Pass | An expired receipt was refused, including real browser confirmation. | [Evidence](browser-candidate.json) |
| 24 | Expired snapshot refused. | Pass | Expiry of a still-referenced memento prevented approval. | [Evidence](trial.json) |
| 25 | Revoked owner refused. | Pass | Old bearer refused, replacement owner could not spend the previous receipt. | [Evidence](trial.json) |
| 26 | Cross-workspace requests refused. | Pass | A second rehearsal with matching filename and bytes could not use the source run. | [Evidence](review.json) |
| 27 | Intervening file modification protected. | Pass | Editor saves and source renames/deletes survived refusal. | [Evidence](review.json) |
| 28 | Replacement-style external save protected. | Pass | Replacement-style saves completed before/after the transaction survived. | [Evidence](review.json) |
| 29 | Concurrent confirmations produce at most one effect. | Pass | Two competing confirmations returned 200 and 409 with exactly one file effect. | [Evidence](trial.json) |
| 30 | Consumed restoration cannot be repeated. | Pass | Resubmitting a consumed source or receipt refused; matching request key found original terminal run. | [Evidence](review.json) |
| 31 | Interrupted snapshot preparation handled. | Pass | Injected reservation failure and hard exit before reservation produced no published protected edit. | [Evidence](recovery.json) |
| 32 | Interrupted publication handled. | Pass | Hard exits during transacted writes and before commit preserved a complete edited document. | [Evidence](recovery.json) |
| 33 | Interrupted database update handled. | Pass | Intent insert failure left bytes unchanged; interrupted terminal SQL update reopened uncertain without replay. | [Evidence](recovery.json) |
| 34 | Recovery after process termination verified. | Pass | Ten child exits and two application reopens per cut point checked actual bytes and status. | [Evidence](recovery.json) |
| 35 | Repeated restart remains consistent. | Pass | Second reopen had identical status and zero additional reconciliation events. | [Evidence](recovery.json) |
| 36 | Storage ceiling enforced. | Partial | App store held eight full-size snapshots and refused further bytes. System storage is outside this measurement, see 40. | [Evidence](trial.json) |
| 37 | Snapshot record ceiling enforced. | Pass | 32 empty snapshots filled the record ceiling and the next reservation refused. | [Evidence](trial.json) |
| 38 | Retention limit enforced. | Partial | Monotonic expiry blocked access and the production sweep removed expired RAM records. No system-log expiry proof. | [Evidence](review.json) |
| 39 | Workspace shutdown cleanup verified. | Pass | Closing the workspace cleared all advertised snapshots and restart restored no authority. | [Evidence](trial.json) |
| 40 | No unintended sensitive-data persistence. | Fail | SQL and model checks passed. Documented TxF overwrite undo creates a separate disk-backed before-image, outside the snapshot controls. | [Evidence](README.md) |
| 41 | File Explorer workflow verified. | Pass | Explorer displayed actual restored CRLF text; disk content matched independently. | [Evidence](browser-candidate.json) |
| 42 | Approval Center workflow verified. | Pass | Desktop and narrow viewport showed preview, reject, expired, conflict and approved outcomes. | [Evidence](browser-candidate.json) |
| 43 | Task Manager reports actual outcome. | Pass | Related task displayed completed after a successful restore; ambiguous restarts remained uncertain. | [Evidence](browser-candidate.json) |
| 44 | Notifications delivered exactly once. | Pass | Per-run feed contained exactly one operation_completed for the restore. Both the edit and restore had visible completion notices. | [Evidence](review.json) |
| 45 | Citation consistency verified. | Pass | Stale references refused after edit and restore, then reindex resolved the original citation. | [Evidence](review.json) |
| 46 | Previous performance budget preserved. | Pass | Matched protected-edit p95 deltas +4.11, +1.28, +9.49 ms, all within the original 10 ms budget. | [Evidence](paired.json) |
| 47 | Complete original Phase 9.02 checklist reassessed. | Pass | All original gates have been reassessed individually in the table below. | [Evidence](review.json) |
| 48 | Applicable regression suites passed. | Pass | Retained Phase 8 full regression and static receipts, including builds, wheel, MCP, journeys and frozen evaluations. | [Evidence](regression.json) |
| 49 | Independent engineering review completed. | Pass | Fresh competing editors, byte reads, unrelated model requests and the interrupted matching-save challenge reviewed. | [Evidence](review.json) |
| 50 | Final retention decision justified. | Pass | Reject TxF publication because the application's snapshot contract cannot cover the Windows overwrite undo copy. | [Evidence](README.md) |

## Original P09.02 requirements reassessed

The historical disposition is copied from the original ledger. The new assessment concerns the bounded transaction candidate, with checks 59–60 on the final retained product. Under the documented storage limitation, 58 of 60 pass and two remain partial. This does not change the archived 41/60, 10 failed and nine not fully demonstrated.

| ID | Original requirement | 9.02 result | 9.03 reassessment | Observation | Source |
|---|---|---|---|---|---|
| 01 | Eligible approved edit creates a valid snapshot. | Pass | Pass | Approved protected edit created an eligible source; consumption checked for every fixture. | [Evidence](eligible.json) |
| 02 | Rejected edit produces no unintended snapshot. | Pass | Pass | Rejecting a protected edit preserved the original and created no snapshot for that run. | [Evidence](review.json) |
| 03 | Failed edit cannot claim successful undo availability. | Pass | Pass | Injected reserve/dispatch/intent failure created no new eligibility. | [Evidence](review.json) |
| 04 | Unsupported operation is handled correctly. | Pass | Pass | Restore-only fields on create returned 422. | [Evidence](review.json) |
| 05 | Maximum snapshot size is enforced. | Pass | Pass | Oversize source refused; exact limit succeeded. | [Evidence](trial.json) |
| 06 | Aggregate storage ceiling is enforced. | Pass | Partial | Application payload ceiling held. Volume-managed extra before-images could not be included in that ceiling. | [Evidence](trial.json) |
| 07 | Correct owner association is preserved. | Pass | Pass | Paired owner and handover checks. | [Evidence](trial.json) |
| 08 | Correct workspace association is preserved. | Pass | Pass | Second workspace refused same name and bytes. | [Evidence](review.json) |
| 09 | Correct file association is preserved. | Pass | Pass | Different sibling with identical bytes refused. | [Evidence](review.json) |
| 10 | Original operation association is preserved. | Pass | Pass | Preview returned the authorized original run. | [Evidence](eligible.json) |
| 11 | Short English text restores exactly. | Fail | Pass | Short English original matched disk and snapshot was consumed. | [Evidence](eligible.json) |
| 12 | Hindi content restores exactly. | Fail | Pass | Hindi original matched disk and snapshot was consumed. | [Evidence](eligible.json) |
| 13 | Hinglish content restores exactly. | Fail | Pass | Hinglish original matched disk and snapshot was consumed. | [Evidence](eligible.json) |
| 14 | Unicode content restores exactly. | Fail | Pass | Unicode original matched disk and snapshot was consumed. | [Evidence](eligible.json) |
| 15 | Emoji content restores exactly. | Fail | Pass | Emoji original matched disk and snapshot was consumed. | [Evidence](eligible.json) |
| 16 | Markdown content restores exactly. | Fail | Pass | Markdown original matched disk and snapshot was consumed. | [Evidence](eligible.json) |
| 17 | LF line endings restore exactly. | Fail | Pass | LF original matched disk and snapshot was consumed. | [Evidence](eligible.json) |
| 18 | CRLF line endings restore exactly. | Fail | Pass | CRLF original matched disk and snapshot was consumed. | [Evidence](eligible.json) |
| 19 | Supported empty content restores exactly. | Fail | Pass | Empty original matched disk and snapshot was consumed. | [Evidence](eligible.json) |
| 20 | Supported near-limit documents restore exactly. | Fail | Pass | 32,768-byte original matched disk and snapshot was consumed. | [Evidence](eligible.json) |
| 21 | Undo requires explicit user initiation. | Pass | Pass | Undo initiated from an explicit UI action. | [Evidence](browser-candidate.json) |
| 22 | Undo requires independent approval. | Pass | Pass | Original edit receipt refused for the restoration. | [Evidence](review.json) |
| 23 | Preview does not modify the file. | Pass | Pass | Two preview reads and Escape preserved bytes. | [Evidence](review.json) |
| 24 | Rejection preserves current file contents. | Pass | Pass | Reject preserved edit and eligibility. | [Evidence](browser-candidate.json) |
| 25 | Expired approval is refused. | Pass | Pass | Expired receipt refused at UI/API. | [Evidence](trial.json) |
| 26 | Expired snapshot is refused. | Pass | Pass | Expired memento refused. | [Evidence](trial.json) |
| 27 | Revoked owner is refused. | Pass | Pass | Previous owner received 401. | [Evidence](trial.json) |
| 28 | New owner cannot reuse a previous owner's approval. | Pass | Pass | New owner received 409 using old receipt. | [Evidence](trial.json) |
| 29 | Cross-workspace restoration is refused. | Pass | Pass | Cross-workspace source denied. | [Evidence](review.json) |
| 30 | Real document workspace remains read-only. | Pass | Pass | Ordinary workspace refused restore (403). | [Evidence](trial.json) |
| 31 | Intervening content change blocks restoration. | Pass | Pass | Independent successful save protected. | [Evidence](review.json) |
| 32 | Deleted source blocks restoration. | Pass | Pass | Removed source refused without recreating name. | [Evidence](trial.json) |
| 33 | Renamed source is handled safely. | Pass | Pass | Renamed source refused. | [Evidence](trial.json) |
| 34 | Replaced source is handled safely. | Pass | Pass | Identical-content replacement refused. | [Evidence](trial.json) |
| 35 | Superseded snapshot cannot restore older content. | Pass | Pass | Earlier protected source superseded. | [Evidence](trial.json) |
| 36 | Concurrent confirmations cause at most one file effect. | Not demonstrated | Pass | Two concurrent confirmations produced one effect. | [Evidence](trial.json) |
| 37 | Repeated matching requests remain idempotent. | Pass | Pass | Matching submissions returned same receipt and terminal run. | [Evidence](review.json) |
| 38 | Double-click behavior is safe. | Not demonstrated | Pass | Concurrent confirms modeled duplicate activation; browser action uses the existing busy guard. | [Evidence](trial.json) |
| 39 | Lost acknowledgement is recoverable. | Pass | Pass | Lost terminal acknowledgement recovered without reexecution. | [Evidence](review.json) |
| 40 | Late responses preserve correct final state. | Not demonstrated | Pass | After a later completion, the delayed preview arrived. The browser withdrew the stale approval and displayed the completed record at both widths. A stale API receipt returned 409. | [Evidence](browser-candidate.json) |
| 41 | Snapshot-storage failure is handled correctly. | Pass | Pass | Injected reserve failure kept original. | [Evidence](review.json) |
| 42 | File publication failure is handled correctly. | Pass | Pass | Injected publication refusal, edited bytes retained, no new eligibility. | [Evidence](review.json) |
| 43 | Database transaction failure is handled correctly. | Pass | Pass | Aborted intent insertion and hard exit within terminal transaction checked. | [Evidence](recovery.json) |
| 44 | Interrupted restoration recovers consistently. | Not demonstrated | Pass | Two reopens after each cut, complete bytes and no replay. | [Evidence](recovery.json) |
| 45 | Successful restoration consumes the snapshot. | Not demonstrated | Pass | Every successful final restore consumed its snapshot. | [Evidence](eligible.json) |
| 46 | Consumed snapshots cannot be reused. | Not demonstrated | Pass | Every consumed source refused on reuse. | [Evidence](eligible.json) |
| 47 | Expired snapshots are cleaned up. | Pass | Pass | Passive production sweep removed expired RAM records. | [Evidence](review.json) |
| 48 | Workspace shutdown cleans up snapshots. | Pass | Pass | Application shutdown and hard restart emptied store. | [Evidence](recovery.json) |
| 49 | Repeated edits preserve bounded resource usage. | Pass | Partial | Application record count and payload were bounded. Additional rollback storage and its lifetime could not be accounted to the workspace. | [Evidence](README.md) |
| 50 | Session handover preserves authorization boundaries. | Pass | Pass | Revocation and new pairing denied old receipt. | [Evidence](trial.json) |
| 51 | File Explorer displays current contents. | Pass | Pass | Explorer showed the actual restored document. | [Evidence](browser-candidate.json) |
| 52 | Approval Center displays accurate restoration details. | Pass | Pass | Preview before disclosure, rejection and independent approval checked. | [Evidence](browser-candidate.json) |
| 53 | Task Manager displays the correct operation outcome. | Pass | Pass | Related completed task and truthful ambiguous restart status. | [Evidence](recovery.json) |
| 54 | Notification Center reports restoration exactly once. | Not demonstrated | Pass | One restore terminal feed event. | [Evidence](review.json) |
| 55 | Document indexing remains consistent. | Not demonstrated | Pass | Index after restore and reindex matched exact text. | [Evidence](review.json) |
| 56 | Citation validity is rechecked. | Not demonstrated | Pass | Unsupported stale references returned 404. | [Evidence](review.json) |
| 57 | Keyboard navigation works. | Pass | Pass | Enter, Escape and focus return at both viewport sizes. | [Evidence](browser-candidate.json) |
| 58 | Responsive layouts remain usable. | Pass | Pass | Dialog fit the 390 px and 1280 px viewports. | [Evidence](browser-candidate.json) |
| 59 | Existing performance improvements are preserved. | Pass | Pass | Final retained source, generated files, frozen requests and performance gates compared. | [Evidence](regression.json) |
| 60 | Complete applicable regression verification passes. | Pass | Pass | Retained-product test groups and static checks rerun. | [Evidence](regression.json) |
