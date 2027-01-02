# Phase 8.02 acceptance checklist

~~~text
BASELINE AND PROFILING

01. Existing startup measurements reproduced.
02. Fresh-process benchmark verified.
03. Server import dependency tree analyzed.
04. Direct and cumulative import costs distinguished.
05. Expensive dependencies identified.
06. Mandatory dependencies classified.
07. Optional dependencies classified.
08. Entry-profile dependencies documented.
09. Optimization candidate selected using evidence.
10. Candidate risks and expected benefits recorded.

IMPLEMENTATION AND CORRECTNESS

11. Controlled import optimization implemented.
12. Existing public interfaces preserved.
13. Authentication startup preserved.
14. Configuration validation preserved.
15. Workspace permissions preserved.
16. Database initialization preserved.
17. API route registration preserved.
18. Runtime readiness remains accurate.
19. Settings reload remains functional.
20. Graceful shutdown remains functional.

FIRST-USE AND RELIABILITY

21. First relevant feature activation succeeds.
22. Repeated feature activation succeeds.
23. Concurrent first use is handled correctly.
24. Missing optional integration is handled correctly.
25. Partially installed dependency behavior is verified.
26. Initialization failure preserves documented behavior.
27. No duplicate runtime resources are introduced.
28. Event-loop responsiveness is preserved.
29. Backend restart succeeds.
30. Installed-wheel startup succeeds.

PERFORMANCE AND REGRESSION

31. Baseline and candidate measurements are comparable.
32. Primary performance result independently repeated.
33. First-use latency measured.
34. Complete first-workflow latency measured.
35. Backend working set measured.
36. Backend private memory measured.
37. No material resource regression remains.
38. Applicable regression suites pass.
39. Raw measurements and documentation are preserved.
40. Final retain-or-revert decision is justified.
~~~

## Evidence and disposition

The 40 items above are the checklist saved before editing production. The rows below score the experiment against it. Items 18, 26 and 28 failed on the candidate. Reverting the import restores the accepted implementation. A passed measurement or investigation item records completion of the check even when its result supports rejection.

| ID | Status | Implementation or boundary | Test procedure and result | Evidence |
|---|---|---|---|---|
| 01 | Passed | Unchanged historical sampler | Run the verbatim 8.01 child 20 times before the edit. Compare import, health, runtime and Windows memory. | [reproduction.json](reproduction.json) |
| 02 | Passed | Fresh interpreter per observation | Launch a new isolated executable, timestamp its first stdout marker and assert the source root. | [experiment.py](experiment.py) |
| 03 | Passed | Desktop and CLI entry imports | Trace server help, Typer help and a configured lifespan using the real adapter factory. | [profiles.json](profiles.json) |
| 04 | Passed | Exclusive versus inclusive costs | Read indentation and parent links in the import trace. The 1.56 ms adapter directly imports a 1,445 ms subtree. | [workflow-imports.json](workflow-imports.json) |
| 05 | Passed | Cost attribution | Compare FastAPI, HTTPX, agent parent packages, OpenAI and CLI-only imports against the measured paths. | [README.md](README.md) |
| 06 | Passed | Mandatory work | Inspect create_app, lifespan and open_runtime for admission, settings, history, workers and release ordering. | [README.md](README.md) |
| 07 | Passed | Optional work | Check the trace against the local MCP import site, provider exports and channels. Classify absent SDKs separately. | [README.md](README.md) |
| 08 | Passed | Entry profiles | Inspect Profile, server.main, CLI and gateway entry points. Exercise source, production desktop, wheel and one-shot tests. | [checks-final.json](checks-final.json) |
| 09 | Passed | Candidate selection | Trace the default, nonselected provider through the real factory, including its SDK import. | [workflow-imports.json](workflow-imports.json) |
| 10 | Passed | Pre-edit hypothesis and gates | Record the SDK, first-use, validation, loop and failure-precedence risks before editing the factory. | [README.md](README.md) |
| 11 | Passed | Controlled production edit | Move one import below both checks in make_provider. Replay both copies, then reverse that patch. | [candidate.patch](candidate.patch) |
| 12 | Passed | Public Python and entry contracts | Run test_phase2_contracts, provider/CLI tests and the installed package checks with the candidate present. | [checks-candidate.json](checks-candidate.json) |
| 13 | Passed | Admission and session ownership | Require 401 before pairing on every TCP run. Run pairing, payload, owner rotation and expiry tests. | [workflow.py](workflow.py) |
| 14 | Passed | Validation and credential protection | Test invalid endpoint, selected-provider failure, strict config reads, masked writes, revisions and public settings. | [diagnostics.json](diagnostics.json) |
| 15 | Passed | Workspace permissions | Exercise pinned workspace reads, restricted paths, linked-directory exclusions and single-use approvals. | [checks-final.json](checks-final.json) |
| 16 | Passed | Database lifecycle | Initialize fresh SQLite, run migrations, restart, check lease release, and replay crash tests. | [checks-final.json](checks-final.json) |
| 17 | Passed | Route registration | Run test_phase2_contracts::test_api_methods_and_paths in both HTTP profiles; use real endpoints in each comparison. | [checks-candidate.json](checks-candidate.json) |
| 18 | Failed candidate gate | Readiness and failure state | Compare paired health for a broken SDK plus default selection. Agent remains unavailable in both, but baseline error becomes ok. | [diagnostics.json](diagnostics.json) |
| 19 | Passed | Settings reload | Activate from Settings, repeat reload, check same binding and routing tasks; run settings and lifecycle tests. | [diagnostics.json](diagnostics.json) |
| 20 | Passed | Graceful shutdown | Measure shutdown and assert closed clients, cleared runtime, released lease; exercise cancel-before-serving and bounded drain. | [checks-final.json](checks-final.json) |
| 21 | Passed | First activation | Select the fixed local adapter, reload, check ready and complete a registered read with a synthetic file. | [series-1.json](series-1.json) |
| 22 | Passed | Repeated activation | Repeat reload and tool read; assert binding identity and verify repeated use in every fresh child. | [series-2.json](series-2.json) |
| 23 | Passed | Concurrent activation | Submit four simultaneous paired reloads, assert one acquired provider and precisely two routing tasks. | [diagnostics.json](diagnostics.json) |
| 24 | Passed | Missing optional integration | Run test_only_explicit_mcp_servers_are_considered and the real approved stdio child in a disposable environment. | [checks-candidate.json](checks-candidate.json) |
| 25 | Passed | Partial SDK installation | Intercept openai._client in a fresh process. Check failed selected reload, remove hook, then verify same-process recovery. | [diagnostics.json](diagnostics.json) |
| 26 | Failed candidate gate | Initialization error parity | A simulated missing or partial SDK plus unselected settings changes the first factory error and health classification. | [diagnostics.json](diagnostics.json) |
| 27 | Passed | Resource ownership | Count successful constructions across four requests and a restart, then assert both real clients closed. | [diagnostics.json](diagnostics.json) |
| 28 | Failed candidate gate | Event-loop responsiveness | Sample a 5 ms timer across concurrent first activation. Healthy run maximum lateness rises from 142 to 1,239 ms. | [diagnostics.json](diagnostics.json) |
| 29 | Passed | Backend restart | Re-enter the same app lifespan after closure, repair selection and verify routing and lease cleanup. | [diagnostics.json](diagnostics.json) |
| 30 | Passed | Installed wheel | Build/install offline outside checkout. Verify module origin, unauthorized denial, pairing, document retrieval, real adapter activation and closure. | [wheel.py](wheel.py) |
| 31 | Passed | Comparable sources and fixtures | Alternate equally compiled temporary source trees in adjacent pairs, same interpreter, dataset, adapter and listener. | [experiment.py](experiment.py) |
| 32 | Passed | Independent repetition | Reverse the first arm in the second 20-pair series. Both series reproduce the startup gain and first-use penalty. | [series-2.json](series-2.json) |
| 33 | Passed | First-use latency | Measure cold reload, document preview, first read tool and warm controls in both arms. | [series-1.json](series-1.json) |
| 34 | Passed | Complete first workflows | Measure process launch through usable Files and through the first read after enabling the provider; also observe a visible browser result. | [workflow.py](workflow.py) |
| 35 | Passed | Working set | Read Windows process counters at listener readiness and after warm provider use. | [series-1.json](series-1.json) |
| 36 | Passed | Private memory | Compare private bytes at the identical two checkpoints over 40 processes per arm. | [series-2.json](series-2.json) |
| 37 | Passed | Final resource impact | Inspect CPU, memory, owner release and shutdown. Reject the live-loop delay and restore the original runtime. | [README.md](README.md) |
| 38 | Passed | Applicable regressions | Run full backend, startup, source/wheel, browser/protocol, MCP, Node builds/tests, compilation, Ruff and whitespace checks. | [checks-final.json](checks-final.json) |
| 39 | Passed | Raw sanitized evidence | Retain both series, independent controls, import trees, diagnostics, filtered browser traces and reproduction commands. | [README.md](README.md) |
| 40 | Passed | Retain-or-revert decision | Apply the original gates. Faster browsing cannot compensate for shifted synchronous work and changed failure reporting. | [README.md](README.md) |

**37 passed, 3 failed candidate gates, 40 evaluated.** The 8.02 master-plan checks additionally require comparable real pairing, zero authority before pairing, preserved failure semantics and no worsened warm p95. The browser and TCP samples cover pairing and authority. Failure equivalence failed. Warm paired-to-Connected p95 rose from 137 to 140 ms and warm tool p95 rose by approximately 0.01 ms. Single-machine tails have limited precision. The much larger, repeatable cold first-use penalty independently fails the retain rule. Fresh paint exceeded the 250 ms investigation trigger in both arms.

The review retained the historical 8.01 measurements, production byte identity, new startup tests, candidate diff, source and wheel checks, diagnostics and traces. The Phase 10 model qualification and manual accessibility gates are recorded in the master plan. [Regression evidence](checks-final.json) · [Static comparison](checks-static.json) · [Full report](README.md)
