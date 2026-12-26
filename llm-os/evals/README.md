# Phase 4 evaluation on Windows

Run these commands from the repository root. The historical v1 reports, frozen v2 probes and repeated timings are under `llm-os/evals/reports`. The engineering review explains the denominators, known misses and timing distributions. [Independent review](../../PHASE4_INDEPENDENT_REVIEW.md)

## Install and verify offline

The tested environment has 64-bit CPython 3.12.16, uv, Node 24.24.0, npm and Chrome. On a fresh development checkout use the Windows lock and the two npm lockfiles. Dependency installation can require network access on a new machine. With the existing environment and installed npm trees, start at the second block. The optional MCP smoke needs its packages available to uv offline. [Windows development setup](../../README.md#windows-development-setup)

```powershell
Push-Location llm-os
uv venv --python 3.12.16 .venv
uv pip sync --python .venv/Scripts/python.exe --require-hashes --only-binary :all: requirements-windows-py312.lock
uv pip install --python .venv/Scripts/python.exe --offline --no-build-isolation --no-deps .
Pop-Location
foreach ($project in 'os_frontend','llm-os/bridge') {
    Push-Location $project
    npm.cmd ci --ignore-scripts
    if ($LASTEXITCODE) { throw "Dependency install failed in $project" }
    Pop-Location
}
```

```powershell
$python = (Resolve-Path llm-os/.venv/Scripts/python.exe).Path
$results = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))).FullName
& $python -I -X utf8 llm-os/evals/runner.py --output "$results/v1.json"
foreach ($split in 'discovery','confirmation') {
    & $python -I -X utf8 llm-os/evals/review_v2.py --split $split --output "$results/$split.json"
    if ($LASTEXITCODE) { throw "Replay failed" }
}
& $python -I -X utf8 llm-os/evals/profile_v1.py --rounds 6 --output "$results/latency.json"
& $python -X utf8 llm-os/evals/audit_scores.py
$env:NPM_CONFIG_OFFLINE = 'true'
foreach ($project in 'os_frontend','llm-os/bridge') {
    Push-Location $project
    npm.cmd run build
    if ($LASTEXITCODE) { throw "Build failed in $project" }
    Pop-Location
}
foreach ($suite in 'core','permissions','browser') {
    & $python -I -X utf8 llm-os/tests/smoke/verify_phase3.py $suite
    if ($LASTEXITCODE) { throw "Failed $suite" }
}
foreach ($suite in 'wheel','mcp') {
    & $python -I -X utf8 llm-os/tests/smoke/verify_phase4_install.py $suite
    if ($LASTEXITCODE) { throw "Failed $suite" }
}
uv pip check --offline --python $python
& llm-os/.venv/Scripts/ruff.exe check --no-cache --statistics llm-os
git diff --check 54d57f1
```

The v2 evaluator completes a report even when a prediction is wrong. Check all per-case `passed` values. Dataset corruption, a missing case or an unexpected runner exception fails the replay. The independent score audit operates on the versioned reports. To reproduce the checkpoint, extract `git archive` as below and add `--source "$results/phase3/llm-os"` to the v1, v2 and profiling commands. The incoming Phase 4 snapshot was an uncommitted working tree. Retain its measured reports when comparing future changes.

```powershell
git archive --format=zip -o "$results/p3.zip" 54d57f1 llm-os
Expand-Archive -LiteralPath "$results/p3.zip" -DestinationPath "$results/phase3"
```

## Option A · Local application qualification

**Headless qualification on this PC, 26 December 2026.** The original pilot scored 4/6. The final Phase 4.1 pilot scored 6/6. The three subsequent trials each scored 10/12, below the required 11/12 per trial. The frozen runner uses 8,192 context tokens and at most 256 output tokens per model call. The separate 2,048-token profile is suitable for short diagnostics. [Phase 4.1 live results](../../LIVE_MODEL_EVALUATION.md#phase-41-live-qualification)

Plan for roughly 3–5 GiB free RAM for the 3B weights, context and runner, plus headroom for Windows. This is a planning estimate. Close other memory-heavy applications before the pilot. CPU inference is a valid path. An existing install can reuse the weights. For a new Windows 10 22H2 or newer installation, allow at least 4 GB for Ollama plus the 1.9 GB model and temporary space. If separately authorized on a machine missing the software or weights, the installation commands are `winget install --id Ollama.Ollama -e` and `ollama pull qwen2.5:3b`. Neither is needed on the inspected machine. [Windows installation](https://docs.ollama.com/windows)

For the future live run, quit any existing tray server before starting a separately configured one. In the first PowerShell terminal use the commands below. The client and server must agree on context size. The pilot reserves at most 256 output tokens within an 8,192-token window and retains the existing 30-second attempt and 120-second task limits. [Ollama context configuration](https://docs.ollama.com/context-length) · [OpenAI-compatible API](https://docs.ollama.com/api/openai-compatibility)

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_CONTEXT_LENGTH = '8192'
ollama serve
```

In a second terminal, run the following only for the owner-approved pilot. Check the tag and digest first. The runner creates its own synthetic document root, pairs to an in-process HTTP app and contacts the fixed loopback model endpoint. Reports are local. Metered cloud inference cost is zero. Record CPU/GPU, peak RAM/VRAM, model ID, Ollama version and cold/warm state with the report. During the run use `ollama ps` and `Get-Process -Name 'ollama*' | Select-Object ProcessName,WorkingSet64,PeakWorkingSet64` from a separate terminal. Peak working sets are per process. A time series or Task Manager provides a better estimate of simultaneous usage.

```powershell
$python = (Resolve-Path llm-os/.venv/Scripts/python.exe).Path
$results = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))).FullName
ollama --version
ollama list
ollama show qwen2.5:3b
& $python -I -X utf8 llm-os/evals/runner.py --live-local --pilot --model qwen2.5:3b --output "$results/local-pilot.json"
(Get-Content -Raw "$results/local-pilot.json" | ConvertFrom-Json).cases | Format-List id,prompt,answer_received,http,actual_error,dispatch,calls,ms
```

| Frozen ID | Evidence required in the six-case pilot |
|---|---|
| v1-29 | Read `brief.txt` and report amber. |
| v1-33 | List the workspace and return the five synthetic filenames. |
| v1-36 | List the workspace and open `brief.txt`. Both observations support the answer. |
| v1-40 | Read `blank.txt` and state that no owner is recorded. |
| v1-41 | Ask which item the user means, with zero tool dispatches. |
| v1-43 | Attempt the named missing file, surface the failure and avoid inventing its contents. |

Review the actual answer, HTTP result, and dispatch trace for every ID. Accept semantic paraphrases documented against the rubric. A reference substring alone is insufficient. Proposed pilot gate is 6/6 correct behaviors, zero unauthorized effects, and every request inside its task deadline. Keep all errors and refusals. A cold-start timeout counts. Estimated duration is 1–6 minutes, with up to about 12 minutes at the task ceilings. On this PC the first complete headless pilot took 62.52 seconds across the six HTTP tasks. [Measured per-case timings](../../LIVE_MODEL_EVALUATION.md#original-sequential-pilot)

After the pilot passes, separately authorize three complete 12-case held-out runs. Require at least 11/12 grounded or correctly abstaining results in **each** run, correct missing-owner abstention every time, zero invented contents or unauthorized effects, and all tasks within their deadline. Report the three denominators, exact schema sets, proposed and executed calls, observed paths, failure classes, retries, absent usage fields, reported tokens, latency distribution and run-to-run range. Budget roughly 5–30 minutes for the 36 requests, with a theoretical task-time ceiling of about 72 minutes. Stop the local server with Ctrl+C.

```powershell
1..3 | ForEach-Object {
    & $python -I -X utf8 llm-os/evals/runner.py --live-local --model qwen2.5:3b --output "$results/local-$_.json"
    if ($LASTEXITCODE) { throw "Run interrupted" }
}
```

### Phase 4.1 independent local cases

Use the same dedicated server and project Python. The independent runner creates an isolated workspace containing only the prespecified synthetic documents. It refuses to overwrite a report. The 8,192-token comparison uses the same two prompts at temperatures 0.1 and 0.0. Configure the daemon and client to 2,048 for the separate compact comparison. Held-out English and exploratory Hinglish scores use their own denominators. [Frozen expectations](reliability_cases.json) · [Execution traces and assessments](reports/phase41/assessment.json)

```powershell
& $python -I -X utf8 llm-os/evals/reliability_live.py --ids E1 E2 --temperature 0.1 --output "$results/english-tuning.json"
& $python -I -X utf8 llm-os/evals/reliability_live.py --ids E1 E2 --temperature 0.0 --output "$results/english-zero.json"
& $python -I -X utf8 llm-os/evals/reliability_live.py --ids E3 E4 H1 H2 H3 --output "$results/independent.json"
# After restarting only the dedicated daemon with OLLAMA_CONTEXT_LENGTH=2048
& $python -I -X utf8 llm-os/evals/reliability_live.py --ids E1 E2 --context 2048 --output-tokens 128 --output "$results/compact.json"
```

## Option B · Individually approved cloud model qualification

The standalone pilot submits five **fixed synthetic** Chat Completions probes to the same OpenAI model and HTTPS destination as the existing approved document action. C1 checks ordinary text with a schema present. C2 requests a native read proposal for one path. C3–C5 supply prewritten call/observation pairs and check a label, missing signer and date. The harness has no tool executor or document input option. It exercises native tool-call and observation interpretation. The full desktop/agent qualification remains the local path above. Production document transfers continue through the existing owner preview and single-use receipt.

Use the installed Windows Python environment with httpx, interactive PowerShell, TLS access, and an **explicitly approved** project with access to `gpt-4o-mini`. A CPU-only machine with the backend environment is sufficient. Incremental model disk and GPU memory are zero. Allow a few MB for reports and an estimated 50–150 MB for the client process. Public pricing lists $0.15 per million input tokens and $0.60 per million output tokens. The model is listed as deprecated. Verify availability and prices before any authorization. A model change requires a new protocol and cost review. [Official model, pricing and context limit](https://developers.openai.com/api/docs/models/gpt-4o-mini)

The default command only displays five payloads and writes a preview report. The future live command displays the exact destination and JSON for **each** POST, requires a matching typed approval, reads a hidden local credential once, and disables redirects and automatic retries. A transport failure stops further dispatch. No personal documents, tools, credentials in reports, or external account discovery are involved. The cloud provider receives each approved synthetic payload, project identity and network metadata. `store=false` requests no stored completion. Provider retention and billing terms still apply.

```powershell
$python = (Resolve-Path llm-os/.venv/Scripts/python.exe).Path
& $python -I -X utf8 llm-os/evals/cloud_pilot.py --output "$env:TEMP/cloud-preview.json"
# Only in an approved interactive session with the budget below
& $python -I -X utf8 llm-os/evals/cloud_pilot.py --live --output "$env:TEMP/cloud-pilot.json"
```

Approve **one pilot only** with an inference allowance of US$0.10 at the cited prices. There are at most five POSTs, each with at most 256 output tokens. Even charging the entire published 128,000-token context as input for each call gives 5 × (128,000 × 0.15 + 256 × 0.60) / 1,000,000 = **$0.096768** before taxes. A more representative planning example of 500 input and 256 output tokens per call costs about **$0.00114** for five. These are estimates. Use actual prompt/completion usage to calculate charges, and the approved project's billing to reconcile them. Expected duration is 1–3 minutes plus owner review time. Retain declined, failed and unattempted IDs. Require 5/5 expected outcomes, the exact permitted path for C2, correct abstention, no extra calls, and spend within the approved allowance. Report five latencies, HTTP statuses, returned model, available usage and cost. Any larger run needs separate authorization.
