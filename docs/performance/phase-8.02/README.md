# Phase 8.02 · Application startup experiment

**Rejected and reverted, 1 January 2027.** Deferring the OpenAI-compatible adapter let a configured user with no model selected see their first file about 1.20 seconds sooner in Chrome. The first provider activation then took about 1.15 seconds, stalled the live event loop and changed the health result for a broken SDK. The original production source is byte-for-byte restored. [Full comparison](#measured-outcomes) · [Failure and concurrency checks](#failure-behavior-and-first-use-reliability) · [40-item acceptance ledger](ACCEPTANCE.md)

## Decision protocol recorded before editing the runtime

The accepted 8.01 timer imports the server, creates a configured app with an injected provider and pairs an in-process client. Twenty unchanged launches reproduced 777.3 ms import, 999.4 ms launch through health, 2.51 ms activation, 64.15 MB working set and 50.40 MB private bytes. The injected provider bypasses the default adapter factory. This experiment adds a distinct configured desktop scenario with a real loopback listener, the normal factory and the default provider selection, followed by selecting the supported local adapter. Both a usable file listing and the first local tool result after activation count as outcomes. [Unchanged reproduction](reproduction.json)

Python executes module-level code the first time a process imports a module. Defining request models, importing their dependencies and registering routes all take time. The server builds a FastAPI app at import. The CLI builds the requested profile and starts Uvicorn. Its lifespan sets up pairing and workspace authority, strictly reads configured settings, attempts to start the model runtime, opens/reconciles eligible history and starts expiry handling. It then lets the server accept requests. A paired desktop can manage files and settings with no selected model. Health distinguishes this state from an active agent and from an adapter failure.

The fixture-free server import trace attributes 157 ms inclusive to the MCP tool import, only 1.09 ms direct. Almost all of that interval initializes its parent packages. The optional MCP SDK is already imported inside connector activation. In the separately traced configured workflow, the default factory imports the custom adapter **before** checking the provider name and fixed endpoint. The adapter imports the OpenAI SDK, which spent 1,445 ms inclusive and 2.33 ms direct in that diagnostic run. The adapter spent 1.56 ms direct. Its inclusive time already contains the SDK. Importing it defines classes and loads SDK resources. Creating the client, acquiring its transport and starting runtime tasks are separate operations. [Entry traces](profiles.json) · [Workflow trace](workflow-imports.json)

**Hypothesis.** Move only the adapter import below both existing checks in `runtime.make_provider`. A desktop without a selected provider should avoid this work until a valid provider is requested. Local read-only, rehearsal and injected providers already bypass this branch. CLI, gateway and configured startup with a valid selection must still construct and validate their provider in the original lifecycle. Explicit selection must still fail through the established provider-error path if construction fails. No new cache, task or loader is proposed.

**Risk and decision.** Python caches a successful import for later requests in the same process. If the user activates a model from Settings, a cold SDK import could delay that request and block other work on the event loop. An incomplete package combined with invalid settings could also change which error wins. Retain only a reproducible startup improvement larger than between-run variation with equivalent failure behavior, an acceptable first-use trade-off, preserved loop responsiveness, and no worsened warm p95 under the master plan. A material transfer of the SDK pause into live settings activation or a changed health failure classification rejects this one-change candidate, even if Files opens faster. Keep measurements and restore only this import if rejected.

Use ordinary timings for A/B, separate instrumented probes for attribution. Alternate arm order by pair and reverse the starting order in series two. Use 20 fresh processes per arm per series. Both arms use copies of the same source layout, freshly compiled bytecode, the same installed dependency set and isolated empty SQLite history. Neither import profiling nor competing test suites belong inside the comparison.

## Dependency map

Times below are direct / cumulative milliseconds from one instrumented process each. The desktop rows use the configured workflow trace unless marked entry help. The CLI help rows use the Typer entry. Each parent is the importer on that run. A package requested through an initializing parent can occur twice in the import trace. The JSON preserves those rows in execution order as `[module, self_us, cumulative_us, parent]`. Top-level calls from a function or the script have a null import-tree parent. Check the call sites for their runtime owners. Times from separate runs and nested parent/child costs cannot be summed.

| Group and module | Importer or owner | Direct / inclusive ms | Use, possible change and risk |
|---|---|---:|---|
| A · FastAPI | API application | 1.48 / 451.11 | Every HTTP profile needs routes, dependencies and request validation. Delaying composition risks missing routes. |
| A · API security | Actions router | 3.07 / 46.43 | Loopback admission, sessions and owner validation. Available before serving any protected operation. |
| A · config schema | Config loader | 27.95 / 60.31 | Types and strict configured validation. Changing when validation runs could hide invalid settings. |
| A · session storage | Run store | 3.24 / 8.25 | History, migrations, lease and restart reconciliation have lifespan ordering constraints. |
| A · API library | API application | 39.81 / 40.86 | Registers document, memory and conversation routes. Actual document work runs when requested. |
| B · Uvicorn | Server | 1.39 / 96.38 | Required for the shipped HTTP listener. An ASGI-only import saving would need confirmation on real TCP. |
| B · HTTPX | API application | 1.35 / 162.79 | Also used by model transports, error types and network integrations. Moving one annotation cannot remove these other edges. |
| B · prompt_toolkit | Typer CLI entry help | 1.31 / 214.51 | Interactive terminal input. A later CLI-specific investigation could check first prompt and noninteractive commands. |
| B · rich.markdown | Typer CLI entry help | 2.28 / 101.84 | Terminal output rendering. Shared submodules can already load from other callers. |
| B/C · cron service | cron package, requested by cron tool | 1.45 / 5.14 | CLI and gateway create schedulers. Desktop tool imports share type and package definitions. |
| C · documents, reads and tools | API library, workspace, agent tool registry | included above | Read, index and query use pinned workspace authority. The workflow opens a real preview and invokes the registered read tool. |
| D · OpenAI SDK | custom provider | 2.33 / 1,444.59 | Installed core dependency, runtime use specific to selected adapters. Constructing the fixed-endpoint client happens separately. |
| D · openai.types | OpenAI SDK | 3.13 / 760.17 | Importing generated request/response types pulls in related type packages. The trace includes a 499 ms responses subtree. |
| D · openai.lib.streaming | OpenAI SDK | 0.92 / 629.78 | Streaming imports assistant and beta types even though the factory has yet to create a client. The SDK total already includes both this and the types row. |
| D · MCP wrapper | API application | 1.03 / 162.77 | Most time belongs to eager parent package initialization. The SDK, stdio child and tool advertisement wait for explicit approval. |
| D · LiteLLM, channel SDKs, optional readers | provider exports, channel manager or feature methods | absent from desktop startup trace | Existing feature-local imports. No measured startup saving to claim for these SDKs. |
| E · custom provider import on the declined path | runtime.make_provider | 1.56 / 1,446.15 | Imported even when the factory will decline selection. This is the sole experimental change. |

HTTP routes (A) depend on profile configuration and runtime interfaces (B). A configured provider may call an integration (D). An authorized feature (C) may open a connector (D). The apparent optional MCP cost illustrates the opposite direction too: importing the wrapper executes `nanobot.agent.__init__`, which imports shared agent classes. No connector process is created by that import. The SQL-backed document index does not imply a heavy document parser runs at startup. [Workflow import tree](workflow-imports.json) · [Server and CLI help trees](profiles.json)

## Entry profiles and implementation

| Entry | Construction and dependence on this change |
|---|---|
| Local read-only desktop | Default server. No model or provider is needed to pair and browse. An explicitly selected local model or injected local provider uses a separate branch in `open_runtime`. |
| Configured desktop | `--configured` reads settings strictly, attempts runtime activation, publishes degraded model readiness when appropriate, and exposes repair routes. Default selection reaches the experimental factory branch. Valid custom selection still constructs the adapter before publishing the agent. |
| Rehearsal | `--rehearsal` optionally resumes an app-owned workspace by ID. It follows the local branch and retains its approval and isolation rules. |
| Agent CLI and gateway | Both use configured runtime creation and provider ownership. CLI input, channel management and scheduling are profile-specific. One-shot fixtures and partial-start tests exercise construction and cleanup. |
| Source and wheel | Both expose `nanobot.server`, its app, factory and main. Source also has a forwarding script. The wheel smoke imports the installed distribution from outside the checkout and pairs and reads a fixture document. |

**Before.** Strict settings → enter runtime → import adapter and SDK → check provider name and endpoint → construct client or signal no provider → initialize eligible history → serve → pair → first file.

**Candidate.** Strict settings → enter runtime → check provider name and endpoint → import adapter and SDK only for a valid selection → same client, runtime, history, admission and pairing sequence. If the user later selects the adapter, a synchronous import can now run inside the first live reload. The unchanged factory signature, dependency injection, local-only endpoint checks, close ownership and route definitions are visible in the single-function patch. [Experimental diff](candidate.patch)

## Measured outcomes

The following table pools two alternating series (40 fresh processes per arm). Time is milliseconds, memory is decimal MB and Δ means candidate minus baseline. The fixed fixture starts with one text file and an empty SQLite database. It creates one synthetic conversation for the memory lookup. All response clocks include client-side decoding. Launch-to metrics include synthetic setup, authentication where indicated and actual loopback HTTP. Later workflow metrics include earlier operations in the fixed sequence. Same-process client and backend contributions are both included in CPU and memory. Shutdown includes Uvicorn's polling and draining. Individual request, CPU and wall times overlap. Regression suites ran outside the timing series. Light source inspection and ordinary host activity were possible during collection.

| Measurement | Baseline median / p95 [min–max] | Candidate median / p95 [min–max] | Median Δ | Δ % |
|---|---:|---:|---:|---:|
| Python launch to marker | 46.60 / 59.92 [41.93–63.22] | 47.07 / 53.61 [38.49–56.12] | 0.46 | 1.00% |
| Server module import | 973.28 / 1055.81 [862.56–1088.55] | 967.90 / 1066.88 [807.50–1146.86] | -5.38 | -0.55% |
| Launch through HTTP listener readiness | 2445.32 / 2662.96 [2178.02–2769.69] | 1300.95 / 1424.25 [1151.08–1480.59] | -1144.37 | -46.80% |
| Launch through paired health | 2563.60 / 2805.89 [2299.71–2904.50] | 1422.85 / 1589.97 [1275.29–1610.20] | -1140.76 | -44.50% |
| First paired health request | 4.09 / 4.81 [2.87–5.41] | 4.19 / 5.34 [2.87–5.56] | 0.11 | 2.61% |
| First workspace listing request | 40.92 / 55.81 [35.93–57.03] | 42.99 / 58.18 [35.41–63.07] | 2.07 | 5.06% |
| Launch through verified Files listing | 2607.26 / 2857.61 [2336.90–2956.90] | 1472.38 / 1642.19 [1312.06–1673.27] | -1134.88 | -43.53% |
| First conversation listing | 6.25 / 7.59 [5.21–8.64] | 6.51 / 7.45 [5.19–8.38] | 0.25 | 4.07% |
| First memory listing | 5.83 / 6.82 [4.57–7.54] | 5.81 / 7.00 [4.83–7.32] | -0.02 | -0.31% |
| First task-history page | 7.38 / 9.69 [5.81–11.28] | 7.79 / 9.53 [6.10–10.87] | 0.41 | 5.59% |
| First document preview | 7.38 / 9.23 [5.88–10.54] | 7.57 / 9.20 [6.35–9.75] | 0.19 | 2.61% |
| First valid provider reload | 31.60 / 38.28 [25.53–38.67] | 1153.83 / 1427.69 [966.90–1442.85] | 1122.23 | 3551.76% |
| First registered read tool | 1.37 / 1.90 [1.07–1.99] | 1.31 / 1.87 [1.08–3.18] | -0.06 | -4.54% |
| Launch through first provider-enabled read | 2680.64 / 2944.88 [2405.89–3034.33] | 2654.44 / 2945.11 [2394.56–3136.99] | -26.19 | -0.98% |
| Repeated settings reload | 4.28 / 5.78 [2.93–7.67] | 3.56 / 5.60 [3.22–6.75] | -0.72 | -16.92% |
| Repeated read tool | 1.09 / 1.36 [0.79–1.56] | 0.88 / 1.37 [0.79–1.51] | -0.21 | -19.10% |
| Working set at readiness (MB) | 87.34 / 87.63 [87.00–87.76] | 67.89 / 68.33 [67.57–68.49] | -19.45 | -22.27% |
| Private bytes at readiness (MB) | 70.59 / 70.89 [70.24–71.00] | 51.14 / 51.60 [50.68–51.85] | -19.45 | -27.55% |
| Working set after use (MB) | 94.86 / 95.08 [94.57–95.22] | 94.83 / 95.07 [94.51–95.17] | -0.02 | -0.03% |
| Private bytes after use (MB) | 76.50 / 76.85 [76.00–76.89] | 76.43 / 76.81 [76.03–76.86] | -0.07 | -0.09% |
| Process CPU through listener readiness | 1835.94 / 2000.00 [1578.13–2109.38] | 984.38 / 1125.00 [812.50–1171.88] | -851.56 | -46.38% |
| Process CPU through warm workflow | 2046.88 / 2218.75 [1781.25–2328.13] | 2023.44 / 2265.63 [1703.13–2406.25] | -23.44 | -1.15% |
| Uvicorn shutdown and lifespan cleanup | 182.75 / 215.98 [141.86–220.35] | 216.46 / 226.40 [197.08–227.42] | 33.71 | 18.45% |

In series one and two respectively, median launch through paired health was 2,516 → 1,425 ms and 2,583 → 1,423 ms. First valid reload moved the other way, 30 → 1,142 ms and 32 → 1,168 ms. The full provider-enabled workflow changed direction between series, 2,633 → 2,642 ms and 2,691 → 2,661 ms. The apparent server-import delta also changed direction. The first Files workflow benefits from eliminating unused SDK work in a browse-only session. A session that later selects a provider still pays the import cost. Memory converges after use and the total-work measurements do not establish a reproducible reduction in the entire provider workflow.

The machine was Windows 11 build 26300, Ryzen 7 5800HS, 8 cores / 16 logical processors and 16 GiB installed. Python 3.12.16, FastAPI 0.168.5, Uvicorn 0.58.0, OpenAI 2.54.0, HTTPX 0.29.0, Pydantic 2.14.4 and LiteLLM 1.115.1 were the installed packages. Available RAM ranged from 2.02 to 2.84 GB at the six host snapshots. Kernel counters include idle ticks, so host busy share is one minus idle divided by kernel plus user deltas. OS page cache, foreground software, power and antivirus activity were uncontrolled. Nearest-rank tails on one laptop describe these runs. No energy, GPU, real inference time or remote-provider latency was measured.

[Series one with every observation and range](series-1.json) · [Independent series two](series-2.json) · [Twenty pre-edit workflow controls](before.json)

## Checks against the original fixture

The unchanged Phase 8.01 child was copied verbatim into both detached source layouts. Its factory injects `FixtureProvider`, so the experimental branch cannot execute. In 20 interleaved fresh processes per arm, the health median moved a little but its p95 moved in the opposite direction. This is a control for machine and source-layout variability. The 1.14 s real-factory gain must not be applied to the historical 997 ms measurement. Host utilization averaged 30.8% and 31.7% over the two primary series. [Raw control readings](controls.json)

| 8.01 control stage | Baseline median / p95 ms | Candidate median / p95 ms |
|---|---:|---:|
| Server import | 1,036 / 1,148 | 1,033 / 1,230 |
| Strict config | 15.58 / 19.58 | 16.04 / 18.73 |
| First database initialization | 34.16 / 39.15 | 32.94 / 37.14 |
| Injected runtime activation | 3.04 / 4.05 | 3.08 / 3.30 |
| Launch to authenticated in-process health | 1,332 / 1,493 | 1,296 / 1,557 |
| Lifespan shutdown | 1.97 / 2.28 | 1.96 / 2.22 |

The separate healthy diagnostic timed the real factory and lifecycle. On the original default selection, the factory spent 1,113 ms before declining. The candidate declined in 0.005 ms. A valid first selection then spent 121 ms in the baseline factory and 1,222 ms in the candidate. The corresponding runtime activations took 124 and 1,224 ms. On restart with a warm SDK the factory took 19 and 12 ms. Timers and concurrent reloads make these attribution readings different from ordinary TCP measurements. First diagnostic strict config reads were 13.27 / 16.63 ms and first database initialization 33.66 / 32.83 ms (baseline / candidate). [Instrumented stage readings](diagnostics.json)

## Production browser and CLI check

`desktop.py` invokes the shipped `server.main --configured` argument path and original FastAPI factory. The harness points the reader, writer and history to explicitly named disposable locations, attaches the built desktop and adapts the Uvicorn listener to an ephemeral loopback port. Chrome runs in a separate process. The pairing code is exchanged through a private pipe. Each fresh profile pairs, opens Files and waits until the actual fixture filename is visible. A same-context revisit repeats pairing and Files. Browser route interception restricts requests to the fixture origin and can affect browser caching. The launch clock includes fixture setup, CLI startup, Chrome launch and Playwright actionability. The browser navigation clock starts after backend readiness.

| Browser stage (20 per arm) | Baseline median / p95 ms | Candidate median / p95 ms |
|---|---:|---:|
| CLI launch through server ready | 2,595 / 2,768 | 1,389 / 1,527 |
| Fresh navigation first contentful paint | 574 / 632 | 572 / 624 |
| Fresh pairing action to Connected | 465 / 538 | 480 / 515 |
| Fresh pairing action through visible file | 1,473 / 1,589 | 1,479 / 1,547 |
| Full launch through visible file | 4,700 / 4,985 | 3,504 / 3,774 |
| Revisit first contentful paint | 88 / 100 | 84 / 96 |
| Revisit pairing action to Connected | 128 / 137 | 128 / 140 |
| Revisit pairing action through visible file | 994 / 1,009 | 994 / 1,006 |

Fresh visible Files improved by 1,195 ms (25.4%). The 250 ms paint investigation trigger fired for both versions. The small rise in warm pairing p95 also precludes an unqualified claim that every warm tail improved. Separate filtered CDP traces contain event names, relative start and duration only. The unchanged HTML, JS and CSS make this comparison a backend startup experiment. [Browser observations](desktop.json) · [Baseline trace](trace-baseline.json) · [Candidate trace](trace-candidate.json)

Installed browser verification used Chrome 159.0.8154.113 and Playwright 1.57.0. Phase 8.01 recorded Chrome 159.0.8154.112. Compare the two arms within this experiment for attribution. The final verification used SQLite 3.54.1, pytest 9.2.0, Ruff 0.17.8, Node 24.24.0 and Vite 6.4.6.

## Failure behavior and first-use reliability

A second fixture loads the actual selected adapter with no inference. Four paired reloads arrive together. A 5 ms coroutine measures how long it must wait to run. A temporary import hook also simulates a missing `openai` package and a missing internal `openai._client` submodule. Removing the hook allows retry in the same interpreter. The test checks worker counts, the displayed health, client closure, history lease and restarting the same app. The installed packages are untouched. These are instrumented single observations per condition. [Diagnostic code](diagnose.py) · [Observations](diagnostics.json)

| Scenario | Original | Candidate | Consequence |
|---|---|---|---|
| Healthy SDK, default selection | Health ok, agent unavailable | Same | Browse and repair possible |
| Healthy SDK, four valid first reloads | One binding, two routing tasks, maximum timer lateness 142 ms | One binding, two routing tasks, maximum lateness 1,239 ms | A synchronous import occupied the live loop |
| No selected provider and SDK absent or partial | Health error, agent unavailable | Health ok, agent unavailable | Candidate masks the previously surfaced package failure until selection |
| Invalid fixed endpoint with healthy SDK | 422 on reload, no binding | Same | Validation precedes client construction |
| Selected provider and SDK absent or partial | 422 on reload, no binding | Same | Repair settings remain accessible |
| Repair and restart after each simulated fault | Four successful reloads share one binding, restart constructs one replacement, both clients close | Same | No duplicate workers, leaked binding or stuck partial module observed |

The CPU and wall-clock results together explain the trade-off. For someone who only browses, the candidate avoids loading roughly 19.5 MB at readiness. For someone who enables the provider, it transfers about 1.12 seconds to the first live Settings action. The tool timer calls the running agent's permission-checked registry directly after the successful HTTP reload and verifies the file content. The local adapter is genuinely constructed and closed. No model call is part of this measurement. A synchronous module import has no application-level cancellation point. A queued cancellation or shutdown must wait for that Python call to return. The startup cancellation regression separately holds activation after acquiring a provider and asks the lifespan to unwind before serving. The existing crash, restart, ownership and Windows drain checks cover other boundaries.

**Decision.** Reject the candidate under the pre-edit criteria. The first-use latency and changed error classification each justify rejection. Warm reload p95 was 5.78 → 5.60 ms pooled, while the warm read-tool p95 was 1.36 → 1.37 ms. Full shutdown took roughly 34 ms longer at the median; Uvicorn polling prevents attribution of this difference to resource cleanup alone. The factory has no new background work or permission path.

## Regression and final state

| Verification | Observed result |
|---|---|
| Full backend | 513 passed, 1 existing optional Matrix skip on both the candidate and the restored source. The original suite had 509 passes. Four added cases cover absent/partial adapter errors, concurrent first reload and cancellation during startup. |
| Runtime, permissions and reliability | The full suite includes CLI and gateway one-shot fixtures, provider lifecycle, strict settings, SQLite, budgets, execution, cancellation and ownership. Targeted permissions replay passed 54, agent reliability passed 55 and crash recovery passed 5. Targeted suites overlap the full-suite count. |
| Browser and protocol | 13 passed including source startup, local loopback protocol, re-pairing, restart and Vite proxy. Task workflows passed 6, onboarding passed 10 and Settings passed 4. |
| Distribution and integrations | Both arms passed installed-wheel pairing, retrieval, configured repair, real adapter construction and closure. Both passed the real approved local MCP stdio smoke with teardown. |
| Frontend and bridge | Both production builds passed. Command tests passed 3 and window tests passed 7 on Node 24.24.0. The first final-tree pass used the shell's Node 22.14.0 and both unit scripts failed to import TypeScript. The complete matrix was replayed with the cached baseline Node on the process PATH. |
| Static and source checks | Python compilation, scoped Ruff, repository critical Ruff and Git whitespace passed. Full Ruff matched all 27 inherited finding locations and rules. The runtime bytes match the Phase 7 Git object. The full production package has an empty diff against HEAD. |

**Disposition: 37/40 checklist items passed.** The failed candidate requirements were accurate failure reporting at readiness (#18), initialization failure parity (#26) and event-loop responsiveness (#28). The historical 8.01 receipt verifier also passed its 12 benchmark groups and 40 mapped requirements. The experiment kept its regression tests and evidence. Production architecture and the release gates retain their existing definitions. [Acceptance ledger](ACCEPTANCE.md) · [Candidate checks](checks-candidate.json) · [Initial Node 22 attempt](checks-node22.json) · [Final checks](checks-final.json) · [Static checks](checks-static.json)

## Windows reproduction and rollback

From the repository root, use the Phase 7 revision shown above and the installed locked Python and Node environments. Baseline reproduction and the pre-change profile assume an unchanged product source tree. The two-arm scripts copy the backend package into temporary directories, normalize `runtime.py` to the checkpoint and apply the saved patch only to the candidate copy. Keep other production files at that checkpoint. They clean up their own temporary directories. The working Phase 8.01 receipts remain separate. Each new receipt overwrites only its matching 8.02 file.

~~~powershell
$py = (Resolve-Path llm-os/.venv/Scripts/python.exe).Path
$run = 'docs/performance/phase-8.02'
if ((node --version) -ne 'v24.24.0') {
    $cachedNode = Get-ChildItem "$env:LOCALAPPDATA/npm-cache/_npx/*/node_modules/node/bin/node.exe" |
        Where-Object { (& $_.FullName --version) -eq 'v24.24.0' } | Select-Object -First 1
    if (!$cachedNode) { throw 'Select the installed baseline Node 24.24.0 on this shell PATH.' }
    $env:Path = $cachedNode.DirectoryName + ';' + $env:Path
}
function Checked([scriptblock]$step) {
    & $step
    if ($LASTEXITCODE -ne 0) { throw "Check failed with exit $LASTEXITCODE" }
}
Checked { & $py -I -X utf8 "$run/preflight.py" }
Checked { & $py -I -X utf8 "$run/experiment.py" before }
Checked { & $py -I -X utf8 "$run/experiment.py" compare }
Checked { & $py -I -X utf8 "$run/diagnose.py" }
Checked { & $py -I -X utf8 "$run/controls.py" }
Push-Location os_frontend
try { Checked { npm.cmd run build } } finally { Pop-Location }
Checked { & $py -I -X utf8 "$run/desktop.py" }
Checked { & $py -I -X utf8 "$run/regression.py" final }
Checked { & $py -I -X utf8 "$run/regression.py" static }
Checked { & $py -I -X utf8 "$run/verify_receipts.py" }
~~~

For candidate-only package regression, use a disposable checkout with the same phase files and local dependencies. Apply `git apply docs/performance/phase-8.02/candidate.patch`, run `regression.py candidate`, then reverse just that patch with `git apply -R docs/performance/phase-8.02/candidate.patch`. Verify `git diff --exit-code HEAD -- llm-os/nanobot/runtime.py`. The A/B timing commands reconstruct both versions without applying anything to the working source.

**Next investigation.** For a separately authorized startup experiment, profile interactive terminal imports in one-shot CLI or gateway startup. Only terminal editing needs the prompt toolkit; measure first interactive prompt latency too. For 8.03, the existing 250 ms cold-paint trigger and the production trace support measuring the rendering path against the minimal control before selecting a UI change. This experiment provides evidence for that decision. Starting 8.03 requires separate authorization. Phase 7.13 #37/#38, actual assistive technology, physical touch, native software keyboard and Windows contrast theme retain their manual gates. Phase 10 P04.03 retains the original 6/6 pilot, ≥11/12 per trial across three trials, missing-owner abstention, zero invented contents or unauthorized effects, and deadline requirements.

## Interview notes

- **Eager and lazy loading.** The original factory imports the adapter on entry. The experiment waits until it knows a valid local adapter is needed. Moving the line changes when Python does work.
- **Python imports and module caching.** Python finds and executes the module and its dependencies and caches successful modules in `sys.modules`. Every fresh server process pays its own first import. A second successful import usually returns the cached object.
- **Dependency graphs and circular dependencies.** The server imports the API application, which imports a tool in an agent package. A module can execute parent package initializers before reaching that tool. In a cycle, a second module may observe its parent before all names are defined. The candidate changes one edge and introduces no new module.
- **Dependency injection.** Tests can provide a deterministic factory to `create_app`. That makes the historical measurement safe and repeatable. It also bypasses the default factory where this particular cost occurs.
- **Cold and warm starts.** The A/B children use fresh interpreters and empty histories with normal Windows filesystem caching. A warm reload reuses a running interpreter and the active binding. A browser revisit reuses the Chrome context.
- **Startup and first-use latency.** Launch through a verified file listing answers when a person can browse. Settings reload through a tool result answers when a newly enabled provider-backed runtime can do local work. Reporting both exposes shifted work.
- **Event-loop blocking.** An async handler can call synchronous Python code. Importing an SDK inside the handler occupies the loop thread, so a ready health request, shutdown callback or cancellation cannot run until control returns.
- **Profiling and benchmarking.** Import profiling identifies the parent and children consuming time. It adds overhead. Use separate ordinary launches to decide whether the whole application improved.
- **Variability, median and p95.** Sort individual observations. The median describes the middle of the sample. Nearest-rank p95 for 20 samples is the 19th observation. A couple of slow launches can move it, so compare independent series and preserve all samples.
- **Performance and maintainability.** A one-line import move is easy to maintain and undo. An asynchronous loader with cancellation, ownership and retries would have a different cost and failure contract and would need its own experiment.

**Why did the earlier benchmark miss this?** Its configured runtime used an injected fixture provider. That benchmark accurately measured its own path. A real configured factory with default selection exercised an additional SDK import during lifespan.

**Why not remove the apparently expensive MCP import?** Its inclusive time includes the imported agent package and ordinary shared configuration. The separately installed MCP SDK did not appear in the desktop startup trace.

**How could you tell whether work disappeared?** Compare launch through Files, launch through first provider activation and local tool use, and CPU and memory at both checkpoints. Observe whether the SDK has entered the process and compare cold and warm reloads.

**What would you tell an SDE or AI engineering interviewer?** “I reproduced the original one-second startup, then checked which provider path the fixture exercised. I isolated one SDK import and measured both browsing and turning on the real local adapter, with inference disabled. I used the end-to-end timings, event-loop delays and failure behavior to make the decision.”
