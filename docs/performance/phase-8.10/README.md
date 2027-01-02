# Integrated verification

The browser pairs with one local backend. A visible watcher hints that a terminal event exists. The authenticated feed owns delivery. The backend bounds file projections, opens scoped SQLite snapshots, indexes authorized text and fits complete user turns before calling a deterministic provider. The integrated review checks that the same user's actions, durable state and visible results survive these optimizations together.

The intake manifest records the exact bytes and Git status before any correction. Compare the historical frontend and backend with shipping code, then repeat controlled function pairs on the same data. Run timing workloads serially, discard only declared warm-ups, retain unusually slow observations, and separate diagnostic GC/tracing from ordinary operation. Verify correction tests before the final regression and test a manifest-derived clean copy with local dependencies. Live qualification and physical accessibility retain their original gates.

## Reproduce on Windows

Use the existing Python 3.12 environment, locked frontend and bridge dependencies, installed Chrome, and Node 24 on PATH. Run from the repository root. The samplers use synthetic temporary workspaces and loopback. For comparisons, the pinned Git revision must be locally available. Benchmark commands refresh receipts in this directory. Preserve any prior run as a separate copy before repeating.

```powershell
$py = (Resolve-Path 'llm-os/.venv/Scripts/python.exe').Path
$review = 'docs/performance/phase-8.10'
$env:npm_config_offline = 'true'
$env:UV_OFFLINE = '1'
$env:UV_LINK_MODE = 'copy'
$env:PIP_NO_INDEX = '1'
function Check([scriptblock]$action) {
    & $action
    if ($LASTEXITCODE -ne 0) { throw "Command exited with $LASTEXITCODE" }
}
Check { node --version }
Check { npm.cmd --prefix os_frontend run build }
Check { & $py -I -X utf8 "$review/environment.py" }
Check { & $py -I -X utf8 "$review/reference_bundles.py" }
foreach ($group in 'api','database','index','reset','context','execution','capacity','transport') {
    Check { & $py -I -X utf8 "$review/replay.py" $group }
}
Check { node "$review/notice-order.cjs" after }
Check { & $py -I -X utf8 "$review/pagination.py" }
foreach ($group in 'edges','directory','memory-pages','race','natural','control') {
    Check { & $py -I -X utf8 "$review/extra.py" $group }
}
Check { & $py -I -X utf8 "$review/desktop.py" }
Check { & $py -I -X utf8 "$review/approval_reentry.py" after }
Check { & $py -I -X utf8 "$review/mixed_journey.py" }
foreach ($arm in 'original','final') { Check { & $py -I -X utf8 "$review/delivery.py" $arm } }
Check { & $py -I -X utf8 'docs/performance/phase-8.04/checks.py' '8.10' 'final' }
Check { & $py -I -X utf8 'docs/performance/phase-8.04/checks.py' '8.10' 'eval' }
Check { & $py -I -X utf8 "$review/desktop.py" final }
Check { & $py -I -X utf8 "$review/delivery.py" final final }
foreach ($arm in 'natural','profiled') { Check { & $py -I -X utf8 "$review/extra.py" $arm final } }
Check { & $py -I -X utf8 "$review/final_summary.py" }
Check { & $py -I -X utf8 "$review/summarize.py" }
Check { & $py -I -X utf8 "$review/static_review.py" }
```

The final regression entry builds both packages, runs both frontend unit groups, the independent AI trace, palette and cold controls, diagnostic heap census, process ownership study, restored visibility, browser journeys and frozen retrieval. It also runs the backend, browser groups, crash recovery, installed wheel and local MCP. The eval entry compares frozen case-level misses against the Phase 7 ledger. Individual regression tasks can be replayed by invoking their script and arguments from the shared runner. Use a fresh fixture for each arm.

For a read-only comparison of the proposed public files, run the first command below. To generate a new checkpoint after intentional edits, run the second and third commands and retain the refreshed attestations. The clean copy receives only listed payload files before checking their hashes. It then reuses installed dependency directories, builds production assets in the copy and runs tests against that copy.

```powershell
Check { & $py -I -X utf8 "$review/checkpoint.py" verify }
Check { & $py -I -X utf8 "$review/checkpoint.py" inventory }
Check { & $py -I -X utf8 "$review/checkpoint.py" build }
Check { & $py -I -X utf8 "$review/acceptance.py" }
Check { & $py -I -X utf8 "$review/checkpoint.py" inventory }
Check { & $py -I -X utf8 "$review/checkpoint.py" confirm }
Get-FileHash "$review/public-inventory.json","$review/clean-copy.json" -Algorithm SHA256
git diff --check
git diff --cached --name-only
```

The manifest covers the intended source, documentation and evidence, including tracked public history. The manifest and its clean-copy receipt are companion attestations outside their own recursive hash set. The clean receipt records the manifest SHA-256. Build products, browser profiles, installed dependencies and SQLite files stay outside the payload. Existing licenses, notices and attributions belong to the checkpoint.

The first clean build passed 38 of 40 command groups. Windows refused a hardlink from the offline MCP cache, and the visibility probe requested a second tab in a single-page Playwright context. The checkpoint now copies cached packages into the disposable environment. The native tab probe disconnects Playwright after pairing, switches Chrome tabs through its loopback debugging endpoint, then measures ordinary hidden and frozen activity separately. The first receipt and the intermediate focus-emulated measurement are preserved for comparison. [First clean run](qualification-first-attempt.json) · [Focus-emulated run](visibility-playwright.json) · [Native tab evidence](visibility.json)

[Comparison](comparison.json) · [Environment](environment.json) · [Integrated acceptance](ACCEPTANCE.md) · [Original requirements](TRACEABILITY.md) · [Independent report](../../../PHASE8_INDEPENDENT_REVIEW.md)

A further build-only check found previous content-hashed JavaScript chunks alongside the measured local build. The fresh public build emits only its current files. The runner checks every emitted file against the measured bytes and verifies that none of its HTML, CSS or JavaScript references the extra local chunks. Their names are recorded in the build receipt. The existing local build directory is preserved.

## Intake and source review

The intake captured Git-visible files at the start of the authorized review. For a fresh read-only inventory, the following PowerShell commands print the revision and status, then construct the per-file records in memory. Run them against the working tree whose bytes you want to identify. Git HEAD alone cannot identify an uncommitted tree.

```powershell
git branch --show-current
git rev-parse HEAD
git status --short --untracked-files=all
git diff --cached --name-status
git diff --name-status
$names = git -c core.quotepath=false ls-files --cached --others --exclude-standard
$inventory = foreach ($name in $names) {
    $file = Get-Item -LiteralPath $name
    [pscustomobject]@{
        path = $name
        type = $file.Extension
        bytes = $file.Length
        sha256 = (Get-FileHash -LiteralPath $name -Algorithm SHA256).Hash.ToLowerInvariant()
    }
}
$inventory.Count
```

The review parsed the original measurement receipts, checked the historical benchmark sources and verified the links in all nine previous phase reports and ledgers. Two existing harness files gained optional integrated checks. Their original evidence files retain their intake hashes. The review found no dependency-file changes. [Historical evidence audit](evidence-review.json)
