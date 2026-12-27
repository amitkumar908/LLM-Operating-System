# Journey G revision · secure session handover

The project owner retained a single current local owner and authorized this replacement checklist on 28 December 2026. The original two-concurrently-authorized-tabs journey failed on both desktops. Its observations remain in the original journey JSON and the initial verification report. The new checklist tests rotation, protected requests, persistence and actual effects.

## Owner-approved checklist

G01. Pair Tab A successfully.

G02. Verify Tab A can access authorized application data.

G03. Create a saved conversation from Tab A.

G04. Start a controlled task from Tab A.

G05. Open Tab B and inspect existing session behavior
without independently pairing it.

G06. Verify that Tab B receives only the access permitted
by the documented session architecture.

G07. Independently pair Tab B using the supported pairing
workflow.

G08. Verify Tab B becomes the current authorized owner.

G09. Verify Tab A loses protected access as required by
the existing policy.

G10. Verify revoked Tab A cannot submit new execution
requests.

G11. Verify revoked Tab A cannot approve pending operations.

G12. Verify revoked Tab A cannot change settings.

G13. Verify revoked Tab A cannot modify memory.

G14. Verify revoked Tab A cannot access additional protected
workspace data.

G15. Verify revoked Tab A clears restricted frontend state
upon detecting revocation.

G16. Verify Tab B can restore the authorized saved
conversation.

G17. Verify the original task has the correct documented
lifecycle after ownership changes.

G18. Verify restoring a conversation does not repeat
an existing execution.

G19. Verify matching retained request IDs prevent duplicate
execution within their supported ownership scope.

G20. Verify pending approvals cannot be improperly reused
after ownership changes.

G21. Verify expired sessions cannot regain access through
stale browser state.

G22. Verify reconnecting after backend restart follows
the documented authentication policy.

G23. Verify simultaneous authorized requests from the
current owner preserve execution consistency.

G24. Verify unrelated workspace information remains
isolated throughout the workflow.

G25. Verify no duplicate file effects, unintended tool
calls or unauthorized state changes occur.

## Original acceptance and owner decision

> JOURNEY G — Multiple browser tabs
>
> Open two authorized tabs
> → Open the same conversation
> → Submit an operation from one tab
> → Monitor from another tab
> → Perform concurrent controlled actions
> → Verify consistency
> → Verify no duplicate execution
> → Expire the session
> → Verify restricted state is cleared

**Original result: failed on both builds.** Pairing B replaced A. The original G runner tested this boundary and recorded `simultaneously_authorized_tabs: false`. Its successful boundary assertions never established simultaneous authorization. The project owner chose secure handover for a personal local application. G01–G25 above form the replacement requirement. Historical A–F and all numbered requirements retain their original criteria. [Historical production](production-journeys.json) · [Historical development](development-journeys.json)

## Reconciliation with earlier acceptance

| Record | What the earlier test established | Interpretation under the owner decision |
|---|---|---|
| Phase 7.05, cases 23–28 | B paired, read the same still-running receipt and cancelled a deliberately held turn. No extra submission occurred. | B took over. The test neither established concurrent owners nor established that A's job could finish successfully after rotation. The earlier report now describes the observed handover. |
| Phase 7.08, item 32 | B read the same seeded running receipt. A detected replacement and returned to pairing. | Passed for cross-tab observation across handover. The test advanced synthetic events independently of inference. |
| Phase 7.14, item 52 | A second tab paired and reopened the same saved task. | Passed for authorized reconnect. G05–G19 add direct HTTP denials and controlled active/queued outcomes. |
| Phase 7.14, original G | The second pairing revoked the first. | Failed under its historical wording. Its replacement has independent assertions below. |

## Results on the two desktops

Both runs used Chrome, the actual frontend, the loopback backend, an isolated SQLite database and deterministic local provider. The development run used Vite's proxy. Ordinary pairing happened through each tab's form. Protocol clients retained each fixture's own credential in test memory so the verifier could check authorization even after the old UI disappeared. No credential was transferred between tabs or saved in the results. Settings checks used the configured profile and a disposable configuration file. File checks used an app-created rehearsal root. The clock seam shortened the expiry wait. A second fresh pairing before the restart established that restart alone revoked a still-valid bearer.

| ID | Observed result | Production | Development |
|---|---|---|---|
| G01 | Tab A paired through the terminal-code form and its protected health read succeeded. | Pass | Pass |
| G02 | A listed its own file and could not open the separate workspace conversation. | Pass | Pass |
| G03 | A created the saved conversation through Assistant and read its persisted title. | Pass | Pass |
| G04 | A started one provider call in the UI and a second accepted job waited in the queue. | Pass | Pass |
| G05 | A fresh page in the same browser context showed pairing before any second pairing. | Pass | Pass |
| G06 | Unauthenticated B received HTTP 401 while A still had access. | Pass | Pass |
| G07 | B completed the one-use pairing form. | Pass | Pass |
| G08 | B's new session read the authorized conversation. | Pass | Pass |
| G09 | A's previously valid credential received HTTP 401 on that same conversation. | Pass | Pass |
| G10 | A's new submission received HTTP 401 and created no run. | Pass | Pass |
| G11 | A's decision on its formerly pending file preview received HTTP 401. | Pass | Pass |
| G12 | In configured mode A's PUT and reload both returned 401. B read the same revision and the synthetic configuration bytes were unchanged. | Pass | Pass |
| G13 | Revoked memory creation returned HTTP 401 and the retained note stayed unchanged. | Pass | Pass |
| G14 | Directory, file body and index reads with A's retired credential each returned HTTP 401. | Pass | Pass |
| G15 | A returned to pairing and removed its conversation selector, title and composer. A separate open source panel disappeared on revocation. Re-pairing restored neither the panel nor a private draft and made no new provider call. | Pass | Pass |
| G16 | B reopened the original conversation and retrieved the existing task by ID. | Pass | Pass |
| G17 | After release the active and queued jobs both failed with permission_denied. No late answer committed and the queued provider call never started. | Pass | Pass |
| G18 | Reopening the conversation preserved two original IDs and one provider invocation. | Pass | Pass |
| G19 | The current owner replayed the retained key to the same terminal receipt. A changed payload returned HTTP 409. | Pass | Pass |
| G20 | B could read the cancelled decision record. The old approval returned HTTP 409 and had no byte effect. | Pass | Pass |
| G21 | Expired credential returned 401. Reloading B with browser storage intact still required pairing. | Pass | Pass |
| G22 | A valid pre-restart session received 401 after restart. Fresh pairing restored the same three conversation runs. | Pass | Pass |
| G23 | Two concurrent matching current-owner submissions returned the same run ID and one completed turn. | Pass | Pass |
| G24 | A and the freshly paired owner could not read the unrelated workspace conversation. Its marker stayed separate. Authorized index and memory survived restart. | Pass | Pass |
| G25 | SQLite contained one assistant message, no tool-start events and no file intents. Exactly two provider invocations occurred and the file retained its original bytes. | Pass | Pass |

**25/25 production and 25/25 development.** For independent reproduction, build the frontend and run the following commands from the project root. The independent review removed the fixed development fixture ports. Each invocation owns its frontend and backend listeners. [Executable verifier](session_handover.py) · [Production observations](production-handover.json) · [Development observations](development-handover.json)

```powershell
$py = (Resolve-Path .\llm-os\.venv\Scripts\python.exe).Path
& $py -I -X utf8 docs/ui-audit/phase-7.14/journeys.py production --only ABCDEF
& $py -I -X utf8 docs/ui-audit/phase-7.14/session_handover.py production
& $py -I -X utf8 docs/ui-audit/phase-7.14/journeys.py development --only ABCDEF
& $py -I -X utf8 docs/ui-audit/phase-7.14/session_handover.py development
```

## State consistency across handover

| Boundary | What survives and what is checked |
|---|---|
| Active inference and queue | A job captures its owner's generation. The active provider in G was allowed to return naturally. Its reply failed the execution check and produced no assistant message. The queued task failed before a second call. There is a bounded interval in which a receipt can still show running. |
| Approvals and actual file contents | Pairing invalidated A's pending edit. SQLite recorded `cancelled/session_replaced`. Old credentials returned 401 and a current caller using the old receipt got 409. The target retained its original bytes. |
| Config save or reload | The configured endpoint rechecks the owner after acquiring the reload lock. The permission regression holds the lock, pairs B, releases the lock and observes A's wait return 401. An already published runtime may finish cleaning up its retired provider. G12 additionally checked the actual stored revision and file bytes. |
| Index, memories, conversations | Previously accepted data survives inside its pinned workspace. Restored settings, saved data and execution rights have separate lifetimes. G independently tested two rehearsal identities and inspected the reloaded index and memory through B. |
| Notifications, drafts, search, evidence | Re-pairing starts a fresh notice history and unmounts protected UI after 401. The onboarding group checked that a prior notice did not appear in B. Memory and Files groups checked workspace replacement and superseded reads. G opened a real cited excerpt with an unsent draft and verified both disappeared after loss of authority and fresh pairing. |
| Existing HTTP requests and late results | Revocation denies new protected requests immediately. It cannot recall data already delivered. Guards reject stale 401s from superseded local credentials. React aborts pending reads or checks their identity before updating active state. Controlled provider completion, delayed Files/Memory reads and waiting settings reload exercise separate boundaries. |
| Request identity | The backend checks current authority before resolving a retained key for the conversation. Matching payloads return the same receipt even across handover. Different input for a retained key conflicts. New deliberate submissions use new UUIDs. |

No runtime defect requiring a code change was demonstrated in this review. The correction concerns the earlier characterization of cross-tab authority. Source and execution tests cover the supported single-worker lifecycle. Suspended tabs can retain already displayed information until they make a new protected request.

## Future enhancement outside this decision

If simultaneous sessions later become a product requirement, first specify whether the sessions represent one operator or separate people. Assign independently revocable sessions, define workspace membership, bind approvals to a principal and session, and decide what a revoked worker may finish. Test session-specific logout, expiry, queue ownership, stale decisions and concurrent updates before changing the current contract. Token copying between tabs would give the server no independent revocation boundary.
