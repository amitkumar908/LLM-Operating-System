# Integrated verification on Windows

On 28 December 2026 the paired application passed the [100 numbered workflows](ACCEPTANCE.md). The original run passed six of seven additional journeys. The owner retained single-owner pairing and replaced Journey G with secure handover. A–F were rerun, and revised G passed 25/25 on each desktop. All seven current journeys passed. [Decision and evidence](JOURNEY_G_REVIEW.md) The human accessibility release checks have a separate gate. [Overall report](../../../PHASE7_COMPLETION_REPORT.md) · [Session contract](../../../llm-os/SECURITY.md)

## Procedure and observations

Chrome drove the actual React application. FastAPI's lifespan, SQLite transactions, application pairing and file operations ran locally. The harness supplied the model response, model inventory and small document workspace. The configured profile supports runtime settings. Saved local conversations use the bounded local profile. Journey A crossed that boundary explicitly and checked both restarts. Browser contexts rejected external requests. Each journey received its own disposable directory. Errors and external requests failed the test.

| Journey | Observed in production and development | Result |
|---|---|---|
| A · First use | Paired, finished the guide, opened Files, chose and saved a synthetic model, reloaded, verified configured restart, ran a saved conversation in the local profile, restarted and recovered the response and receipt. | Passed |
| B · Source | Indexed the selected document, asked through Assistant, checked the excerpt and opened the source. A fixture write changed the file bytes. Reinspection identified stale evidence. | Passed |
| C · Memory | Captured provider input before authorization, after linking, after correction and after forgetting. Restarted with the same database and verified the derived context excluded the forgotten value. | Passed |
| D · Approval | Inspected two separately bound rehearsal edit previews. Rejection preserved the original bytes. Approval produced the exact second edit and one completed receipt with a notification. | Passed |
| E · Long task | Minimized Assistant, visited Files and Tasks, refreshed, re-paired, cancelled the outstanding turn, observed the cancellation notice and restarted. History retained one receipt. | Passed |
| F · Recovery | Stopped the server during a held turn, observed disconnection, restarted on the same origin and re-paired. SQLite integrity and foreign-key checks were clean. One cancelled receipt survived. | Passed |
| G · Two tabs | The second owner saw the first owner's saved work. The first tab returned to pairing on its next protected request. Concurrent matching requests under the current bearer returned one ID. Expiry cleared protected UI. Simultaneous monitoring by two authorized tabs remains unsupported. | Failed under original requirement |
| G · Revised handover | Actual pairing in separate pages, revoked reads and mutations, active and queued job termination, preview invalidation, idempotency, expiry, restart and workspace isolation. | 25/25 per build |

The journey JSON has an `assertions_passed` flag for the checks that actually ran. G also records `simultaneously_authorized_tabs: false`. To reproduce G, pair tab A, create a saved conversation and submit once. Open the same origin in B, pair it and reopen that conversation. Trigger a protected refresh in A. A returns to pairing while B still owns the workspace. The second pairing also invalidates pending preview authority. [Production record](production-journeys.json) · [Development record](development-journeys.json)

## Evidence key for the numbered checklist

Paths for the browser groups are under `llm-os/tests/smoke/`. The group names below are accepted by `verify_phase3.py`. The group's source and earlier phase's numbered acceptance record describe the individual assertions. Some groups overlap.

| Key | Executable evidence |
|---|---|
| A–G, Health | [journeys.py](journeys.py) and [readiness.py](readiness.py). Health also injects invalid HTTP 200 readiness and notice payloads, then restores the real API. |
| Browser, Assistant, Files, Memory | `browser` → phase2.py, `assistant` → phase705.py, `files` → phase706.py, `memory` → phase707.py. |
| Tasks, TaskList, Approvals | `tasks` → phase708.py, `task-checklist` → phase708_checklist.py and three targeted cross-feature cases, `approvals` → phase709.py. |
| Settings, Config, Palette, Onboarding, Accessibility | `settings` → phase710.py, runtime/config tests in `core`, `palette` → phase711.py, `onboarding` → phase712.py and `accessibility` → phase713.py. |
| Storage, Execution, Crash, Permissions | `phase5`, `phase6` and `review6`, `recovery` and `permissions` respectively. Crash includes subprocess exit and durable recovery. Phase 5 includes forced database-full rollback. |
| Ground, Load | Frozen original and confirmation scorers under `llm-os/evals/{p6_review,p61,p6_final}`. Workload asserts terminal events, transaction cleanup and bounded admission across three lifespans. [Scores and missed cases](regression-results.json) · [Load samples](backend-workload.json) |
| Windows, Layout, Stability | Window harness in phase-7.04, shell in phase-7.03.1, [current layout evidence](layout/after.json), [lifecycle and latency samples](stability.json), [cold resource timings](cold-timing.json). |

## Additional master-plan checks

Section 6's seven design journeys map to A (first use and Settings), B (documents), A/E (conversation continuity), D (controlled edits), E/F (tasks), and C (memory). Section 35's production and development runs are recorded separately. The selected Concept C baseline still has an owner review step before phase closure.

The final responsive audit covered 7 destinations × 14 viewports and 20 axe scans. The report preserves incomplete automated contrast determinations and their target elements. Zero automated violations, page errors or overflow findings appeared in the matrix. Chrome native zoom ran at 100/125/150/175/200/400 percent. The shell suite exercised eight sizes. The window suite exercised ten open windows, twelve drag steps, 33.41 ms of renderer task time and zero workspace requests during the drag. The long event workload processed 1,024 transitions and retained at most 64 notices. Notification listeners held at 489 after both 10 and 20 operations, falling to 220 after expiry.

Three comparison captures were pixel-identical to their Phase 7.13 counterparts. The 320-pixel Memory view differed in 72 pixels. Visual inspection found the same controls and layout, with a different hover tint on Refresh memory. [Memory capture](layout/after-memory-320.png) · [Reference](../phase-7.13/after-memory-320.png)

## Reproduction in PowerShell

From the repository root use the installed project Python, Chrome and Node 24 with the existing dependencies. The development fixture allocates its own loopback ports and uses the repository’s Vite development proxy table. Other servers and fixtures use disposable directories. Run the build before the browser groups. Use separate commands or stop the sequence on the first nonzero exit.

```powershell
$py = (Resolve-Path .\llm-os\.venv\Scripts\python.exe).Path
$audit = 'docs/ui-audit/phase-7.14'
Push-Location os_frontend
npm.cmd run build
npm.cmd run test:windows
npm.cmd run test:commands
Pop-Location
Push-Location llm-os/bridge
npm.cmd run build
Pop-Location
foreach ($suite in 'core','permissions','reliability','contracts','phase5','phase6','recovery','grounding','review6','browser','assistant','files','memory','tasks','task-checklist','approvals','settings','palette','onboarding','accessibility') {
    & $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py $suite
    if ($LASTEXITCODE) { throw "Suite failed: $suite" }
}
& $py -I -X utf8 "$audit/journeys.py" production --only ABCDEF
& $py -I -X utf8 "$audit/session_handover.py" production
& $py -I -X utf8 "$audit/journeys.py" development --only ABCDEF
& $py -I -X utf8 "$audit/session_handover.py" development
& $py -I -X utf8 "$audit/readiness.py"
& $py -I -X utf8 "$audit/stability.py"
& $py -I -X utf8 "$audit/cold_timing.py"
& $py -I -X utf8 "$audit/layout.py"
& $py -I -X utf8 "$audit/routing.py"
& $py -I -X utf8 docs/ui-audit/phase-7.03.1/verify.py --workflows-only
& $py -I -X utf8 docs/ui-audit/phase-7.04/verify.py --workflows-only
& $py -I -X utf8 llm-os/tests/smoke/verify_phase4_install.py wheel
& $py -I -X utf8 llm-os/tests/smoke/verify_phase4_install.py mcp
& $py -I -X utf8 llm-os/evals/runner.py --output "$env:TEMP/phase714-v1.json"
foreach ($split in 'discovery','confirmation') {
    & $py -I -X utf8 llm-os/evals/review_v2.py --split $split --output "$env:TEMP/phase714-v2-$split.json"
}
& $py -I -X utf8 llm-os/evals/p6_review/review.py grounding --output "$env:TEMP/phase714-original.json"
& $py -I -X utf8 llm-os/evals/p6_review/review.py workload --output "$env:TEMP/phase714-load.json"
foreach ($split in 'regression','confirmation') {
    & $py -I -X utf8 llm-os/evals/p61/evaluate.py $split --output "$env:TEMP/phase714-ground-$split.json"
}
& $py -I -X utf8 llm-os/evals/p6_final/verify.py --output "$env:TEMP/phase714-ground-final.json"
& $py -m compileall -q llm-os/nanobot llm-os/tests llm-os/evals $audit
.\llm-os\.venv\Scripts\ruff.exe check --no-cache $audit
.\llm-os\.venv\Scripts\ruff.exe check --no-cache --statistics .
git diff --check
```
