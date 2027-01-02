# Reproduce the Phase 8.01 audit on Windows

Run from the repository root on the Phase 7 source, with the Phase 8.01 audit files present. Use the installed project environment, Node 24, the locked Node dependencies in both projects and installed Chrome. Each Python command creates a temporary synthetic profile, configuration, workspace and SQLite history. Requests are in-process or on loopback. Browser profiles are disposable. Results overwrite only the corresponding audit receipt. The environment command records aggregate system and version data. Timing scripts retain aggregate counters, selected browser trace event names, and synthetic dataset sizes. Pairing secrets, file contents and credentials are excluded.

## PowerShell

```powershell
$py = (Resolve-Path 'llm-os/.venv/Scripts/python.exe').Path
$audit = 'docs/performance/phase-8.01'
function Checked([scriptblock]$command) {
    & $command
    if ($LASTEXITCODE -ne 0) { throw "Command exited with $LASTEXITCODE" }
}

git branch --show-current
git rev-parse HEAD
git status --short
node --version
foreach ($dir in 'os_frontend','llm-os/bridge') {
    Push-Location $dir
    try { Checked { npm run build } } finally { Pop-Location }
}
& "./$audit/environment.ps1"
Checked { node "$audit/bundle.mjs" }
foreach ($group in 'backend','imports','transport','pages','storage','ai','execution','capacity','startup','stability','browser','render') {
    Checked { & $py -I -X utf8 "$audit/bench.py" $group }
}
```

Run the groups serially on this 16 GiB laptop. Keep normal Chrome sessions and background applications in the same state across candidates. Record any change in power or pressure. The startup matrix launches 60 fresh benchmark Chrome processes sequentially, then separate trace sessions. The stability group includes a 60-second idle interval. The browser group intentionally waits through six heartbeat opportunities and a hidden interval. Checks of real polling time take minutes. The development server is local and stops with its benchmark. The normal production backend and personal database can remain closed.

To retain a second receipt, append `--repeat` to a Python benchmark invocation. It writes to `repeat/`, including the trace companion for startup. The checked-in second series exercises the additive min/max reporting on the inherited samplers. Compare each series as a whole. Minima from the second series are not minima for the first. `browser-initial.json` preserves the first browser run. The final `browser.json` uses a nonmatching memory fixture and verifies the matched file excerpt. Controlled visibility change is synthetic. Browser foreground state in the startup matrix is observed.

```powershell
Checked { & $py -I -X utf8 "$audit/verify_receipts.py" }
Push-Location os_frontend
try {
    Checked { npm run test:commands }
    Checked { npm run test:windows }
} finally { Pop-Location }
foreach ($suite in 'core','tasks','onboarding','recovery') {
    Checked { & $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py $suite }
}
Checked { & $py -m compileall -q llm-os/nanobot llm-os/tests llm-os/evals docs/performance docs/ui-audit/phase-7.14/stability.py }
$ruff = (Resolve-Path 'llm-os/.venv/Scripts/ruff.exe').Path
Checked { & $ruff check --no-cache docs/performance docs/ui-audit/phase-7.14/stability.py }
Checked { & $ruff check --no-cache --select E9,F63,F7,F82 . }
& $ruff check --no-cache --statistics .
# The complete lint scan reports the inherited Phase 7 checkpoint inventory.
Checked { git diff --check }
```

## Receipts and measurement boundaries

All primary benchmark reports use the Phase 7 revision recorded at collection. The initial tree had only audit changes during measurement. New receipts summarize working-tree state by entry count and tracked product differences to avoid saving arbitrary filenames. Earlier receipts list audit paths. UTC timestamps identify the run separately from the commit. Join the bundle report and filtered trace to the environment and startup receipts for their run conditions. Cold and warm refer to the process, profile, route and database conditions specified below. OS caches were uncontrolled. Values are milliseconds except identified bytes, seconds, counts and token estimates.

| Group | Dataset, samples and warm-up | Receipt |
|---|---|---|
| Environment | One Windows CIM/process-volume snapshot, installed package and executable metadata | [environment.json](environment.json) |
| Bundle | One production Vite build in memory, compares emitted JS/CSS bytes against dist, groups Rollup rendered modules. Node default gzip and the stability sampler's gzip settings differ. | [bundle.json](bundle.json) |
| Startup | 20 interleaved fresh processes per condition, same-context revisit, paired production and development routes, minimal HTML control. Traces from separate sessions. | [startup.json](startup.json) · [startup-trace.json](startup-trace.json) |
| Backend startup | 20 fresh Python processes, empty SQLite, configured fixture provider. 100 small validation/serialization and filesystem calls, 5 ms scheduling probe idle and busy. | [backend.json](backend.json) · [imports.json](imports.json) (3 separate instrumented launches) |
| Transport | 1 warm-up, 30 paired loopback HTTP requests with keep-alive and a request-local timing header | [transport.json](transport.json) |
| Pages | 80 files, 80 memories, 80 completed runs with 160 messages, 20 authenticated request rounds with no discarded round | [pages.json](pages.json) |
| Storage | 100/1k/10k messages, 15 warm page/context queries per size, 12 two-commit inserts. Separate 10k memories/5k runs, matched SQL plans, 20 mixed pairs, one deletion. 10/100/500 documents, bounded scopes. | [storage.json](storage.json) |
| AI | 1 warm-up plus 30 two-call reads; 1 warm-up round plus 2 measured rounds of 60 frozen cases. The token probe uses a surrogate vocabulary. | [ai.json](ai.json) |
| Ordinary execution | 40 three-admission batches, intentional provider wait, one or more admissions may cancel before execution starts | [execution.json](execution.json) |
| Capacity | 3 lifecycle cycles, 24 batches, 16 admissions plus 1 expected rejection per batch, duplicate submit, synthetic transient and terminal faults | [capacity.json](capacity.json) |
| Stability / idle | 20 cold starts, warmed routes, 100 Files navigation and Settings open/close cycles, explicit garbage collection at matched checkpoints, 5 document/memory/notice cycles, 60 s idle | [stability.json](stability.json) |
| Mixed browser workflows | 6 passes including first use, two conversations with 2 and 500 messages, 3 process censuses without forced GC, 6 unattended notices inserted at measured phase offsets | [browser.json](browser.json) · [initial sample](browser-initial.json) |
| Component rendering | 4 development sweeps of 5 views using an in-page React DevTools hook. Inclusive render durations overlap ancestors and descendants. Production root commit counts are separate. | [render.json](render.json) |

New multi-observation summaries include count, median, nearest-rank p95, min and max. The imported legacy context comparison returns only a median and size, and full index builds per scope are single observations. The first inherited summary formats omit minima for several series. Matched replays are available for those groups. The startup report contains individual observations. Benchmark files use the installed local Windows tools, production bundles and fixture adapters. Package installation and model qualification are outside the audit runner.

See the [regression and build receipt](verification.json), [40-item acceptance ledger](ACCEPTANCE.md), [complete baseline](../../../PERFORMANCE_BASELINE.md) and [Phase 8 plan](../../../PHASE8_PERFORMANCE_MASTER_PLAN.md).

The resolved backend dependencies are recorded in the [Windows Python lock](../../../llm-os/requirements-windows-py312.lock). The [frontend lock](../../../os_frontend/package-lock.json) and [bridge lock](../../../llm-os/bridge/package-lock.json) identify their dependency trees.
