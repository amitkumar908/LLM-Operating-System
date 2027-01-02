# P09.02 · Bounded undo trial

**Candidate rejected.** Opening and reviewing an undo proposal worked. All 11 guarded restoration attempts preserved the edited file and ended as uncertain. A successful restore, consumption and successful-restore latency remain unverified. The archived candidate is isolated from the retained server and desktop. [Implementation diff](candidate.diff) · [Gate decisions](ACCEPTANCE.md) · [Architecture](../../../REVERSIBLE_ACTIONS_ARCHITECTURE.md)

## Reproduce the candidate

Use the existing Windows Python 3.12 environment, Node 24 on PATH, installed Chrome, offline locked dependencies, and the local Phase 8 Git object. Start in the repository root. The preparation utility verifies the archived patch against a fresh source export and refuses to overwrite differing scratch files. Candidate execution uses temporary synthetic profiles and disposable rehearsal databases.

```powershell
$py = (Resolve-Path 'llm-os/.venv/Scripts/python.exe').Path
$study = 'docs/phase-9/phase-9.02'
$env:UV_OFFLINE = '1'
$env:UV_LINK_MODE = 'copy'
$env:npm_config_offline = 'true'
function Check([scriptblock]$action) {
    & $action
    if ($LASTEXITCODE -ne 0) { throw "Verification exited with $LASTEXITCODE" }
}
Check { & $py -I -X utf8 "$study/prepare_trial.py" }
Check { & $py -I -X utf8 "$study/trial.py" }
Check { & $py -I -X utf8 "$study/boundaries.py" }
Check { & $py -I -X utf8 "$study/retries.py" }
Check { & $py -I -X utf8 "$study/recovery.py" }
Check { & $py -I -X utf8 "$study/noop.py" before }
Check { & $py -I -X utf8 "$study/noop.py" after }
Check { & $py -I -X utf8 "$study/paired.py" }
```

The trial returns success when its observations and safety checks finish. Read the receipt's per-file `exact_restored` fields and terminal statuses to determine the feature verdict. A test program's successful exit does not establish a successful restore.

## Desktop and retained-product verification

```powershell
$trial = (Resolve-Path '.dist/phase-9-trial/os_frontend').Path
if (!(Test-Path -LiteralPath (Join-Path $trial 'node_modules'))) {
    Copy-Item -LiteralPath 'os_frontend/node_modules' -Destination (Join-Path $trial 'node_modules') -Recurse
}
Check { npm.cmd --prefix $trial run build }
Check { npm.cmd --prefix os_frontend run build }
Check { & $py -I -X utf8 "$study/browser.py" baseline }
Check { & $py -I -X utf8 "$study/browser.py" candidate }
Check { & $py -I -X utf8 "$study/regression.py" }
Check { & $py -I -X utf8 "$study/verify_final.py" }
```

The browser harness opens the archived production bundle against a paired disposable rehearsal. It exercises the source run, expiry, exact preview, Escape, rejection, approval, Task Manager, Notification Center and Files at two widths. [Desktop results](browser-candidate.json) · [Complete regression](regression.json)

## How to interpret the experiments

- The baseline measures a second ordinary edit **with known original text**. The candidate measures requesting and confirming a server-chosen restoration. The two-phase workflow avoids manual reconstruction in the preview. Actual restoration failed.
- The same-process alternating study isolates protected edits from ordinary edits in the candidate. A separate alternating two-process comparison selects the actual Phase 8 tree and the archived candidate. All timings exclude human decision time. Distinguish a refused approval's latency from a successful operation's latency. [Component timings and resource observations](trial.json) · [Independent paired runs](paired.json)
- Failure injection covers snapshot preparation, SQLite intent insertion and filesystem publication. Process-death tests use an actual child termination and two reopens per cut point. A native sharing test and a no-overwrite link test check alternative file publication behavior independently of API error translation. [Boundaries](boundaries.json) · [Restart receipts](recovery.json)
- Lost submission and confirmation acknowledgements were checked by discarding responses and retrying with the original key or reading the durable run. The browser received one terminal uncertain notice. [Retry and disclosure checks](retries.json)
- Rollback consists of excluding the trial from the product. All application files, API routes, schemas, browser bundles' source and locks in the retained checkout match Phase 8. The archived patch can be replayed only into a disposable checkout. Existing data requires no migration or cleanup.

## Manual Windows walkthrough

After building the trial frontend above, run this from the repository root in a PowerShell terminal. The existing smoke-test isolation creates a fresh profile, clears model settings and permits only loopback networking. The server prints its pairing code in the terminal. Open the loopback address it prints in a private browser window.

```powershell
$manual = @'
import sys, tempfile
from pathlib import Path
src = (Path.cwd() / ".dist/phase-9-trial").resolve()
back = src / "llm-os"
assert (src / "os_frontend/dist/index.html").is_file()
sys.path[:0] = [str(back), str(back / "tests/smoke")]
from verify_phase3 import isolate
with tempfile.TemporaryDirectory(prefix="p9-manual-") as directory:
    isolate(Path(directory) / "profile", False)
    from nanobot.api.application import create_app
    from fastapi.staticfiles import StaticFiles
    from phase2 import serve
    app = create_app(rehearsal=True)
    app.mount("/", StaticFiles(directory=src / "os_frontend/dist", html=True))
    with serve(app) as url:
        (app.state.workspace / "demo.md").write_bytes(b"First line\r\nSecond line\r\n")
        print(url, flush=True)
        input("Press Enter after closing the private browser window. ")
'@
# Pass source through an environment variable so Windows PowerShell preserves quotes.
$env:PHASE9_MANUAL_SOURCE = $manual
try { & $py -I -X utf8 -c "import os; exec(os.environ['PHASE9_MANUAL_SOURCE'])" }
finally { Remove-Item Env:PHASE9_MANUAL_SOURCE }
```

Pair, open Approvals, choose Actions, edit `demo.md` and check **Keep a temporary undo snapshot**. Preview and approve the edit. Open the undo action and inspect its text, source run and expiry. Press Escape, then reopen and reject. Files should continue to display the edited content. A freshly approved restore reports **uncertain** on the tested Windows host. Inspect the related task and notification. Close the private browser and press Enter to shut down the fixture.

The no-op regression recreates the earlier candidate in a separate temporary source copy. An identical-content protected edit now refuses before publication. An ordinary unprotected no-op retains its earlier contract. [Before](noop-before.json) · [After](noop-after.json) · [Targeted correction](noop-fix.diff)
