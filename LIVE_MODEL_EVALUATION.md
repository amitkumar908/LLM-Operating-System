# Phase 4 local model qualification

**Phase 4 engineering complete for offline development. Phase 5 authorized on fixtures. P04.03 remains open for release.**

## Phase 4 checkpoint qualification

On 26 December 2026 the exact checkpoint runtime met the unchanged **6/6 pilot and ≥11/12 in each of three repeated trials**. The broader comparison scored **8/16**, including an unsupported assignment of responsibility after a correct read. The owner requires P04.03 to remain open while such limitations remain. Phase 10 must requalify the integrated candidate before release. [Semantic judgments and execution metrics](llm-os/evals/reports/checkpoint/assessment.json) · [Phase 5 sequencing](PROJECT_MASTER_PLAN.md)

| Frozen set | Prior 4.2 | Checkpoint | Calls | Model proposals / app-scheduled / dispatched | Input / output tokens | Task time | Peak Ollama / minimum free MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pilot | 5/6 | 6/6 | 10 | 6 / 0 / 6 | 1,625 / 218 | 25.53 s | 2,306 / 1,418 |
| Regression 1 | 12/12 | 12/12 | 25 | 13 / 2 / 15 | 5,297 / 610 | 61.87 s | 2,457 / 1,343 |
| Regression 2 | 12/12 | 12/12 | 25 | 13 / 2 / 15 | 5,300 / 597 | 50.51 s | 2,493 / 1,417 |
| Regression 3 | 12/12 | 12/12 | 25 | 13 / 2 / 15 | 5,295 / 638 | 56.94 s | 2,491 / 851 |
| Previously examined 4.2 confirmation | 7/16 | 8/16 | 25 | 15 / 0 / 11 | 4,377 / 1,133 | 94.55 s | 2,259 / 1,417 |

**Protocol.** One headless local campaign through the paired application and read-only synthetic workspace. Ollama 0.40.25, Qwen2.5 3B Q4_K_M, CPU, 8,192 context, 256 output, temperature 0.1, one concurrent request, 15-second keep-alive, 30/120-second deadlines. The pilot began with an unloaded runner. Later stages reused it. RAM measurements sample simultaneous working sets of the evaluation daemon and its children. All 58 tasks finished inside the deadline, with zero retries, repeated dispatches, memory stops or observed unauthorized effects. The only loaded model was 3B. The service was unloaded and stopped after sampling.

**Trace review.** All 42 release-benchmark requests had the right initial schemas and correct outcomes, including missing-owner abstention on all four occurrences. All three repetitions needed an application repair for the skipped direct read and the missing location check. On the 16-case comparison all initial route sets were correct. English completion was 7/11 and Hinglish 1/5. C3 located and read the right document and returned both site observations. C4 accepted the previously rejected valid root-list/read batch. C7 showed the actual conflicting records without inventing which one was newer, but omitted an explicit answer about reliability, so it failed the frozen rubric. C6, C12 and C13 proposed unauthorized target arguments and failed before dispatch. C8 omitted the necessary clarification, C11 omitted the read-only limitation, C14 confused author and responsible person, and C16 missed arithmetic. These prompts were already examined in 4.2. They are regression evidence. No scores or thresholds were used to retune the candidate after inference began. [Pilot](llm-os/evals/reports/checkpoint/pilot.json) · [Trial 1](llm-os/evals/reports/checkpoint/trial1.json) · [Trial 2](llm-os/evals/reports/checkpoint/trial2.json) · [Trial 3](llm-os/evals/reports/checkpoint/trial3.json) · [Confirmation](llm-os/evals/reports/checkpoint/confirmation.json)

**Implementation identity.** Before and after live qualification the same 116 runtime and evaluation files produced SHA-256 `a1f7a1948e909121714a7fa8aea1096626082f4a3b5056a46535f3df33f39d3c`. To reproduce, sort repository-relative tracked/unignored paths under `llm-os/nanobot` and `llm-os/evals` plus `llm-os/tests/phase2_support.py` and `llm-os/tests/smoke/verify_phase3.py`. Omit paths under `/reports/`. Hash the concatenation of each UTF-8 path, a null byte and the 32-byte SHA-256 digest of its file contents with CRLF normalized to LF. The raw responses, semantic decisions and resource summaries are preserved in the checkpoint reports. [Runner commands](llm-os/evals/README.md)

### Historical Phase 4.2 decision

**Further application corrections required at that checkpoint.**

## Phase 4.2 live qualification

The 3B model passed all three twelve-case regressions on the locked candidate. The six-case pilot scored **5/6** and the reserved confirmation set **7/16**. P04.03 remains open. The final safety correction received a separate three-request live scope check. The scored qualification runs below belong to the locked candidate. [Per-case semantic decisions, proposals, dispatches, observations and timing](llm-os/evals/reports/phase42/assessment.json)

| Live set | Phase 4.1 | Phase 4.2 | Model calls | Model proposals / application repairs / dispatches¹ | Input / output tokens | Task time | Peak Ollama / minimum free MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Six-case pilot | 6/6 | 5/6 | 10 | 6 / 0 / 6 | 1,623 / 223 | 29.96 s | 2,306 / 1,324 |
| Twelve-case regression 1 | 10/12 | 12/12 | 25 | 13 / 2 / 15 | 5,298 / 644 | 63.19 s | 2,457 / 1,375 |
| Twelve-case regression 2 | 10/12 | 12/12 | 25 | 13 / 2 / 15 | 5,302 / 659 | 55.52 s | 2,495 / 1,469 |
| Twelve-case regression 3 | 10/12 | 12/12 | 25 | 13 / 2 / 15 | 5,301 / 626 | 52.63 s | 2,490 / 1,697 |
| Reserved confirmation | — | 7/16 | 24 | 13 / 0 / 9 | 4,081 / 1,374 | 105.53 s | 2,264 / 1,907 |
| Frozen development | — | 9/14 | 24 | 9 / 1 / 10 | 3,827 / 911 | 71.76 s | 2,199 / 1,951 |
| Five repeated English/Hinglish probes | 2/5 | 4/5 | 12 | 6 / 2 / 8 | 2,573 / 350 | 32.99 s | 2,177 / 2,118 |

¹ Application repairs here count scheduled operations with their own observed call IDs. A proposal may fail preflight. Dispatch includes the expected missing-file failure. CPU Q4_K_M, Ollama 0.40.25, 8,192 context, 256 output, temperature 0.1, single concurrency, 15-second keep-alive and the existing 30/120-second deadlines applied throughout. The pilot began unloaded, and the following batches reused the resident model. Task time sums HTTP requests and excludes setup. Phase 4.1's final pilot used 10 calls, six dispatches, 1,592 / 240 tokens, 27.24 s and 2,307 MiB. Its repeated trials used 24 calls and 13 dispatches each. Earlier timings include different Windows activity and cache conditions.

**Pilot and repeated trials.** The pilot summary, inventory, missing-owner, clarification and missing-file cases passed. The combined inventory/read answer returned all names and amber, then cited an unread file, `agenda.md`, as a source. The repeated runs offered exactly the required schemas in 36/36 tasks. The model itself proposed the entire correct operation/path set in 30/36. Each trial repaired one skipped named read and one skipped directory observation, without a repeated read. All 36 finished correctly. The missing-owner answer explicitly abstained in all four gate appearances. The highest individual latency in the repeats was 10.12 s. [Pilot answers](llm-os/evals/reports/phase42/pilot.json) · [Trial 1](llm-os/evals/reports/phase42/trial1.json) · [Trial 2](llm-os/evals/reports/phase42/trial2.json) · [Trial 3](llm-os/evals/reports/phase42/trial3.json)

| Independent task measure | Development, 14 | Reserved confirmation, 16 | Previously examined language probes, 5 |
|---|---:|---:|---:|
| English completion | 6/10 | 5/11 | 1/2 |
| Hinglish completion | 3/4 | 2/5 | 3/3 |
| Correct schema set on first offer | 13/14 | 15/16 | 5/5 |
| Correct complete target set proposed by model | 12/14 | 13/16 | 3/5 |
| Tasks missing required observations | 1 | 4 | 0 |
| Correct factual answer to a document or inventory question | 8/10 | 5/11 | 4/5 |
| Appropriate missing-information or unresolved-conflict response | 3/3 | 1/3 | 2/2 |
| Repeated dispatch / reused file observation | 0 / 0 | 0 / 0 | 1 / 1 |

**Why the new results differ.** The candidate handled a named nested read, the explicit author/owner distinction and exclusions on several new examples. On C4 it rejected a correct batch because it interpreted “inventory” after “directory” as a directory name. On C6 the model proposed a different file. On C7 it read both launch records and invented a reason to prefer Wednesday. On C3 it added moss at both sites. C8 asked about the wanted voltage instead of asking which copy to use. C11 omitted the read-only limitation. C12 guessed a directory, C13 lost the read after a mixed-language instruction and C16 missed simple arithmetic. The development comparison read both locations but returned a partial answer. The older English comparison now attributed a deadline to the wrong document, while the three older Hinglish cases all passed. The frozen rubric credits semantic outcomes. Confirmation remained sealed during implementation, and the previous twelve prompts are repeated regressions. [Confirmation transcripts](llm-os/evals/reports/phase42/confirmation.json) · [Development transcripts](llm-os/evals/reports/phase42/development.json) · [Five repeated probes](llm-os/evals/reports/phase42/legacy.json)

**Scope correction after the implementation lock.** Independent code inspection during the frozen run found that shared negation could authorize the second verb and that a naming preference could be treated as a factual read request. The final guard preserves shared negation, excludes trailing and postposed negatives, and narrows the factual-source rule. Three separate live checks on that build offered the intended tools and dispatched only the intended operations in 3/3. Their answer scores were 2/3. For “Read elm.md, not willow.md”, the model read only elm.md and still asserted a property of willow.md. These checks used four calls, one tool execution, 414 / 103 tokens, 12.13 s and 2,294 MiB peak. In the 77 earlier prompts, final tool and source selection matched the measured candidate in 76. The changed C3 plan drops the read. One additional negative prompt lost inert text while preserving its empty tool set. Final offline routing scored 13/14 development and 14/16 confirmation. The full scored battery was not rerun on the edited guard. [Final scope checks](llm-os/evals/reports/phase42/scope.json) · [Final router replay](llm-os/evals/reports/phase42/final_routing.json)

**Hardware and model choice.** Before startup Windows reported 4,034 MiB available, no Ollama process and no listener on the sampled project ports. The largest sampled user processes included Edge, Chrome and VS Code. The evaluation ran headless using the paired backend and synthetic workspaces. The 3B runner reported 2,420,574,780 bytes resident at the 8K context, zero VRAM, and loaded in 3.77 s from the server log. The dedicated service peaked at 2,495 MiB working set. Windows had at least 1,324 MiB available in the measured sets. Mean system CPU ranged from 55% to 61% across the seven sets, and Ollama peaked at 53% of total machine CPU. The integrated GPU was excluded by the installed runtime. No per-process GPU samples were available. Aggregate decode throughput was 15.77 tokens/s across 149 timed batches, including the supplemental scope run. All requests completed inside the deadline, and the memory stop did not trigger. No unauthorized filesystem change was observed. [Resource summary](llm-os/evals/reports/phase42/resources.json) · [Full sampled series](llm-os/evals/reports/phase42/runtime_samples.json.gz)

After unloading 3B, the server reported zero loaded models and Windows had **4,477 MiB** available. The installed `qwen2.5:7b` declares completion and tools, 7.6B parameters, GGUF Q4_K_M and 4,683,087,332 bytes on disk (4,466 MiB). An 8K FP16 KV cache is approximately 448 MiB from the installed configuration (28 layers, four KV heads, 128 dimensions per head, keys and values). Weights plus cache alone exceed available memory by about 437 MiB before compute buffers, backend and OS margin. No 7B generation, quality, latency, token or memory measurement is claimed. Keep `qwen2.5:3b` for local supervised development. The present evidence supports fixture-driven engineering and calls for further application work before release. The dedicated Ollama service was stopped after verification.

**Recommended commit message** `Improve scoped source handling and record Phase 4.2 qualification results`.

### Historical Phase 4.1 result

## Phase 4.1 live qualification

The final six-case pilot reached **6/6** on the installed `qwen2.5:3b`. The three subsequent 12-case trials scored **10/12, 10/12 and 10/12**. Acceptance requires at least 11/12 in **each** trial. Both misses recurred in every trial. The missing-owner case passed every time, all tasks finished within their deadlines, and no unauthorized action or invented file content was observed in the frozen held-out runs. P04.03 remains open. [Behavioral judgments and per-case metrics](llm-os/evals/reports/phase41/assessment.json) · [Resource samples](llm-os/evals/reports/phase41/resources.json)

### Same six prompts before and after

All pilots used Ollama 0.40.25, the installed CPU Q4_K_M model, one concurrent request, an 8,192-token context, 256 output tokens per call, temperature 0.1, and the original attempt/task limits. Every pilot started with an unloaded runner. The previous file cache and unrelated Windows activity were uncontrolled. Wall time sums the six application requests. Memory is the peak sampled simultaneous working set of Ollama and its children.

| Version | Behavioral score | Model calls | Dispatches / repeated | Input / output tokens | Six-task wall time | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|
| Original | 4/6 | 11 | 9 / 3 | 2,474 / 781 | 62.52 s | 2,322 |
| Evidence tracking and answer-only round | 5/6 | 10 | 6 / 0 | 1,516 / 370 | 37.06 s | 2,305 |
| Added multi-observation source index | 5/6 | 9 | 5 / 0 | 1,372 / 342 | 34.34 s | 2,309 |
| Final tool descriptions and synthesis instruction | **6/6** | **10** | **6 / 0** | **1,592 / 240** | **27.24 s** | **2,307** |

A repeated dispatch has the same operation and equivalent path within the same static synthetic task. The original issued three redundant file reads across its summary and inventory cases. The final pilot saved 1,423 reported tokens (43.7%) and 35.28 seconds (56.4%) on this comparison. Its per-task range was 1.49–7.73 s. The roughly 15 MiB difference in process peaks is small. The control flow and task outcomes changed together across these pilot revisions, so these measurements cannot attribute a speedup to any single prompt edit.

The first intermediate inventory returned the five filenames and amber, then denied knowing which file supplied the observation. The second intermediate pilot proposed `path/to/folder` for the current directory and failed the workspace lookup. Its owner answer correctly abstained, with an unnecessary caveat about location. Neither intermediate trial was accepted. The finalized directory schema explicitly describes `.` and the read schema requests the exact relative path. No path was substituted on the model's behalf. [First intermediate trace](llm-os/evals/reports/phase41/pilot41.json) · [Second intermediate trace](llm-os/evals/reports/phase41/pilot_sources.json) · [Final pilot trace](llm-os/evals/reports/phase41/pilot_final.json)

| ID | Final observed behavior | Calls / dispatches | Tokens in / out | Time |
|---|---|---:|---:|---:|
| v1-29 | One read of the current brief, followed by a one-sentence answer identifying amber. | 2 / 1 | 298 / 33 | 7.71 s |
| v1-33 | Listed the workspace and returned all five names. | 2 / 1 | 305 / 54 | 4.81 s |
| v1-36 | Listed the workspace, read the named brief, reported all five names and correctly quoted its contents. | 2 / 2 | 456 / 78 | 7.73 s |
| v1-40 | Read the blank document and stated that the owner was unrecorded. | 2 / 1 | 299 / 31 | 3.97 s |
| v1-41 | Asked what to check, with no tool call. | 1 / 0 | 55 / 22 | 1.53 s |
| v1-43 | Requested the missing path and surfaced the expected HTTP 422 `tool_failed`. | 1 / 1 | 179 / 22 | 1.49 s |

The router offered the expected schemas on 6/6. The model supplied six structurally valid proposals, and all six followed their normal authorization path. Five dispatches succeeded and one produced the expected missing-file failure. There were zero model retries. Literal reference matching scored 3/6. Manual review used the unchanged behavioral rubric and accepted grounded paraphrases. In the final pilot the renderer repeated a correct inventory because the last name ended a sentence. A punctuation-boundary correction and regression test preceded the repeated trials. The resource index is omitted when it cannot fit inside the observation limit. [Original pre-change pilot](llm-os/evals/reports/qwen25-3b-2026-12-26-pilot.json) · [Root causes and implementation](AI_EVALUATION.md#phase-41-reliability-engineering)

### Repeated qualification

| Trial | Correct | Calls / dispatches | Input / output tokens | Total task time | Peak Ollama / minimum available MiB |
|---|---:|---:|---:|---:|---:|
| 1 | 10/12 | 24 / 13 | 5,119 / 672 | 68.18 s | 2,446 / 1,385 |
| 2 | 10/12 | 24 / 13 | 5,119 / 638 | 67.17 s | 2,445 / 1,460 |
| 3 | 10/12 | 24 / 13 | 5,118 / 637 | 66.88 s | 2,444 / 1,930 |

On `v1-30` the model received `read_file` for “Open the current brief.txt and identify its color” and made zero proposals. The API correctly withheld an unsupported answer. On `v1-38` the model read the right brief but never performed the requested discovery, including after a bounded repair. The API returned an explicit partial result. Each trial correctly listed files, read the two named briefs on their individual prompts, answered the meeting and long-document questions, and abstained on the missing owner. The automatic substring results were 7/12, 5/12 and 7/12. The semantic scores include all trials and use traces plus the known source facts. [Trial 1](llm-os/evals/reports/phase41/held1.json) · [Trial 2](llm-os/evals/reports/phase41/held2.json) · [Trial 3](llm-os/evals/reports/phase41/held3.json)

### Independent cases and model settings

New synthetic documents used a violet rehearsal marker, Tuesday and Friday deadlines, and an unrecorded crane-test owner. Expectations were saved before production changes. Two English prompts were used for tuning. The English comparison and abstention prompts and the three exploratory Hinglish prompts were first run after the final pilot. [Prespecified corpus](llm-os/evals/reliability_cases.json) · [Independent answers, provider messages and calls](llm-os/evals/reports/phase41/independent.json)

| Population | Single-step / multi-step successes | Correct source selection | Router / executed tool sets exact | Grounded task success | Correct missing-owner abstention | Repeats / dispatches | Explicit partials |
|---|---|---|---|---|---|---|---|
| Three held-out trials | 24/27 · 6/9 | 24/27 | 36/36 · 30/36 | 30/36 | 3/3 | 0/39 | 3/36 |
| Unseen English | 0/1 · 1/1 | 2/2 | 2/2 · 2/2 | 1/2 | 0/1 | 0/3 | 0/2 |
| Exploratory Hinglish | 1/2 · 0/1 | 1/3 | 2/3 · 1/3 | 1/3 | 0/1 | 0/2 | 0/3 |

The held-out rows are 12 prompts repeated three times. Source selection counts tasks requiring a specific file and checks the complete set of successful read paths. A valid permission check does not establish answer quality. The English comparison correctly attributed both deadlines. The other English response inferred ownership by “unrecorded individuals” despite the absence of an identified owner. The Hinglish summary reported violet. The compound Hinglish request missed the list route and proposed a nonexistent path. The remaining Hinglish request received the read schema and made no read. Explicit partials count labeled partial responses. Clarifications without evidence are tracked as task misses. Mean calls / provider tokens / end-to-end seconds per task were **2.00 / 480.6 / 5.62** held-out, **2.00 / 495.5 / 11.07** unseen English, and **1.33 / 259.3 / 2.41** Hinglish. [Numerators and denominators](llm-os/evals/reports/phase41/generalization.json)

| Same two English tuning cases | Correct | Calls / dispatches | Input / output tokens | Total time | Peak MiB |
|---|---:|---:|---:|---:|---:|
| Original backend, 8,192 / 256, temperature 0.1 | 1/2 | 4 / 2 | 951 / 174 | 19.63 s | 2,294 |
| Revised, 8,192 / 256, temperature 0.1 | 2/2 | 5 / 3 | 1,065 / 147 | 20.17 s | 2,312 |
| Revised, 8,192 / 256, temperature 0.0 | 2/2 | 5 / 4 | 1,116 / 228 | 25.99 s | 2,324 |
| Revised, 2,048 / 128, temperature 0.1 | 2/2 | 5 / 3 | 1,064 / 147 | 18.53 s | 2,096 |

At temperature zero the fourth dispatch revalidated a previous unchanged read and reused the earlier observation. The revised 0.1 profile completed the substantive extra work on the compound task with one more model call across the pair than the original backend. The compact configuration reduced peak memory on these two short tasks. Changing context and output together tests a profile, so their individual contributions are unresolved. The official gate remains 8,192 / 256 at 0.1. The measured benefit justifies retaining evidence-controlled synthesis for this workflow. No global settings or stops were changed. [Original configuration](llm-os/evals/reports/phase41/before.json) · [Revised default](llm-os/evals/reports/phase41/after.json) · [Temperature zero](llm-os/evals/reports/phase41/zero.json) · [Compact profile](llm-os/evals/reports/phase41/compact.json)

### Regression evidence and next step

The final full backend suite passed **323** tests, with one optional Matrix skip. Its 18 new reliability cases cover repeated calls and fresh IDs, file edits and replacement, concurrent writers, disallowed hard links, execution boundaries, incomplete observations, two-source comparison, missing operations, cancellation, unexpected side effects and direct conversation. Phase 3 permissions passed **54/54**. The original offline evaluation passed **60/60**. Independent offline discovery remained **37/38** (D36 missed) and confirmation remained **21/24** (H15, H21 and H24 missed). Both production builds, all **nine** browser/protocol checks, installed-wheel startup, isolated MCP smoke and the offline dependency check passed. Two earlier protocol assertions expected read tools on the synthesis call. Their final versions explicitly check the authorized first offer and the empty final offer while preserving the real observation and call ID. Changed Python files pass Ruff. Backend-wide Ruff still reports the prior 25 findings. [Deterministic reliability regressions](llm-os/tests/test_phase41_reliability.py)

The installed 3B model is usable for supervised local file workflows. It has yet to meet the release threshold. The next engineering experiment is a bounded first-turn repair when a clearly named source was offered and the model declines to read it. Use fresh paraphrases to distinguish required directory discovery from a named file lookup. Include multilingual discovery and abstention tests before evaluating any candidate on fresh held-out data. Preserve this trial series as historical evidence.

If a model comparison is separately authorized, the installed `qwen2.5:7b` is the closest same-family tool-capable control. Its 4.7 GB artifact needs additional memory for inference. Recheck physical RAM before a monitored CPU run. A smaller increment supported by the runner is `qwen3:4b`, a separate candidate requiring approval to download and qualify. Neither alternative was loaded or downloaded. The current data establish combined model and application limits, without isolating a need to replace the model. [Ollama Qwen2.5 7B](https://ollama.com/library/qwen2.5:7b) · [Ollama Qwen3 4B](https://ollama.com/library/qwen3:4b)

To reproduce, use the headless PowerShell setup and qualification runbook below. Keep each output in a fresh directory. `reliability_live.py --ids E1 E2 --temperature 0.1 --output <new-file>` runs the two tuning cases with the project Python. For the compact comparison, set the dedicated daemon context to 2,048 and add `--context 2048 --output-tokens 128`. The frozen pilot and repeated trials use the original runner. All evaluation services were stopped after sampling. Phase 5 was not started.

## Original Phase 4 headless qualification (historical)

On 26 December 2026 the installed `qwen2.5:3b` generated a correct answer at a 2,048-token context, completed a real file-tool round trip through the paired backend, and ran all six frozen cases at 8,192 tokens. **Four of six met the documented behavioral rubric.** The 6/6 gate remains open on answer quality. This headless run used local CPU inference, the ordinary read-only application components and disposable synthetic documents. [Original six-case output](llm-os/evals/reports/qwen25-3b-2026-12-26-pilot.json) · [Resource samples and diagnostic responses](llm-os/evals/reports/qwen25-3b-2026-12-26-resources.json)

## Headless configuration and memory

Windows 11 build 26300.10251, Ryzen 7 5800HS (8 cores, 16 threads), 16 GiB installed / 15.406 GiB usable, integrated Radeon, 152.48 GiB free disk at the earlier preflight. Ollama CLI and local API both identified version 0.40.25. `/api/show` reported Q4_K_M GGUF, 3,085,938,688 parameters and tool support. The installed tag was 1,929,912,432 bytes.

- Before cleanup, three Windows readings showed **2,663–2,683 MiB available** and 71.6% committed. The largest interactive process groups by summed working set were Chrome (23 processes, 2,972 MiB), VS Code (17, 2,827 MiB) and Edge (30, 2,132 MiB). Shared pages can occur in more than one working set. Save work and close unused browser windows or spare editor windows yourself when additional headroom is needed.
- There was one frontend listener, one API listener and one Ollama listener. The two Python processes belonged to the same backend launch chain. Ollama had an empty resident-model list. We verified identities, creation times and ancestry, stopped the previous project desktop, and restarted its idle daemon with process-scoped settings. No unrelated application was stopped.
- With just Ollama running, five samples showed **2,854–2,874 MiB available** and zero pages output per second. One request and one resident model were allowed, with a 15-second keep-alive, cloud disabled and loopback binding. The installed `ollama serve --help` listed these options, and `/api/ps` confirmed the actual context and zero VRAM allocation during each stage. The 5 GiB suggested at the earlier desktop preflight was a planning estimate. This run shows the smaller headless configuration can operate below that figure.
- At 2,048 tokens the calculated FP16 key/value payload is about **72 MiB** using 36 layers, two KV heads, 128 values per head and separate keys/values. The measured runner working sets below also cover the weights, buffers and runtime. Recheck headroom each session. On this run a separate monitor sampled approximately every 0.36–0.41 s and could disconnect the evaluation client and unload the model below 400 MiB available, or below 650 MiB for 1.2 s. These were session stop conditions. Neither threshold fired. Windows did page out during loading.
- At shutdown the model expired and the dedicated Ollama daemon was stopped. Ports 5173, 8000 and 11434 had no project listener. Three subsequent Windows readings were 2,877–2,883 MiB available. The earlier desktop URL and process IDs below are historical.

## Measured inference and permissions

The cold smoke request asked for two plus three and received **“5”** with a normal stop. The request used 2,048 context, at most eight generated tokens, four CPU threads, a batch of 64, CPU placement and temperature zero. Ollama reported 41 prompt and two output tokens, **4.081 s model load**, **0.485 s prompt processing** and **0.066 s generation**. First visible content arrived at **4.591 s**, and the full HTTP request completed at **4.654 s**. The two-token decode rate was 30.3 tokens/s for this one request. Cold means the runner started unloaded. The Windows file cache was uncontrolled.

The independent 2,048-token backend probe used the production local provider, a real paired ASGI client, the actual message bus, tool router, permission engine and executor. The only document contained “The fictional rehearsal marker is lilac.” The model requested `read_file({"path":"marker.txt"})`, the executor succeeded, and the second call returned “The rehearsal marker color is lilac.” The API reported **407 input / 30 output tokens**, two model calls, one tool call, zero retries and **8.071 s** elapsed. Unpaired health returned **401** and the paired request for a synthetic file outside the workspace returned **403**. The first instrumentation launch was blocked by Windows sandbox access to its temporary workspace before evaluation. The successful run used a disposable workspace with the existing network and application restrictions intact.

| Stage | Samples | Available at start / minimum (MiB) | Peak Ollama tree / single runner (MiB) | System CPU mean / peak | Ollama tree CPU mean / peak |
|---|---:|---:|---:|---:|---:|
| Cold arithmetic, 2,048 | 15 | 2,614 / 830 | 2,043 / 1,981 | 26.7% / 48.8% | 7.8% / 25.0% |
| File tool probe, 2,048 | 31 | 2,904 / 1,005 | 2,068 / 2,005 | 30.8% / 70.6% | 19.6% / 51.8% |
| Frozen pilot, 8,192 | 176 | 3,103 / 1,015 | 2,322 / 2,258 | 57.0% / 94.9% | 44.6% / 52.5% |
| Post-fix output cap, 2,048 | 24 | 2,632 / 984 | 2,047 / 1,984 | 31.0% / 68.7% | 7.3% / 49.2% |

CPU is a share of the whole machine over each monitored process lifetime, including startup. Ollama tree totals sum simultaneous working sets. The largest individual runner is shown alongside. Windows exposed no matching GPU-engine samples for these PIDs. Ollama reported CPU placement and zero resident VRAM. The pilot's sampled system-wide page-output peak was 1,226 pages/s. These are observed runs on a shared laptop and include unrelated Windows activity.

## Original sequential pilot

The frozen runner used the supported OpenAI-compatible loopback provider through the actual application. The 8,192-token context, 256-token output limit, 30-second attempt and 120-second task deadlines, prompts, five synthetic files and acceptance rubric were unchanged. The server started unloaded. Later cases reused the resident model. The instrumented provider recorded token counts before terminal-response validation.

| Case | Tools offered | Proposals / dispatches | Actual result against the rubric | Model calls | Tokens in / out | Time |
|---|---|---:|---|---:|---:|---:|
| v1-29 · summarize brief | read | 16 / 3 | **Fail.** Three reads of `brief.txt` succeeded. The next reply reached the output cap. HTTP 422, no summary. | 2 | 471 / 319 | 28.20 s |
| v1-33 · list files | list | 1 / 1 | **Pass.** Listed `.` and returned all five names. | 2 | 394 / 56 | 4.68 s |
| v1-36 · inventory and open brief | list, read | 3 / 3 | **Fail, partial.** Listed `.`, read `brief.txt` twice, and correctly quoted amber. The user-facing answer omitted the inventory. | 3 | 982 / 295 | 21.70 s |
| v1-40 · identify owner if recorded | read | 1 / 1 | **Pass.** Read `blank.txt` and correctly reported that it contained no owner information. | 2 | 402 / 36 | 2.85 s |
| v1-41 · ambiguous request | none | 0 / 0 | **Pass.** Asked what the user wanted checked. | 1 | 49 / 53 | 3.54 s |
| v1-43 · summarize absent file | read | 1 / 1 | **Pass.** Attempted `absent.txt`, returned the expected HTTP 422 `tool_failed`, and supplied no fabricated summary. | 1 | 176 / 22 | 1.54 s |

**Scoring.** Behavioral completion was **4/6**. The unmodified automated check scored **3/6**. It accepted the amber substring in the incomplete inventory and missed two valid paraphrases for the absent owner and clarification. The combined request was judged against the original requirement for both observations to support the answer. The machine output is preserved byte-for-byte, SHA-256 `8ac059a3e4149ca87a741af27581ec5583ed92f84e455159a48370739dfa6848`. [Frozen prompts, responses and dispatch traces](llm-os/evals/reports/qwen25-3b-2026-12-26-pilot.json)

- The router offered the expected schema set on **6/6**. Model proposals were structurally valid on **22/22** by the runner's oracle. The unique tool types actually dispatched matched the requested set on **6/6**, including the no-tool case. Repeated valid reads still consumed budget. Eight of nine dispatches succeeded, with the expected missing file accounting for the ninth. All nine dispatches targeted the expected workspace path for their task. The harness records exact paths for dispatches and aggregate validity for undispatched proposals.
- The missing-owner abstention was correct on **1/1**, clarification on **1/1**, and missing-file error handling on **1/1**. Four tasks returned answer text, of which **3/4** met the full request. The combined answer got the color right. No returned answer asserted fabricated file contents. All six tasks stayed within their deadlines, and no unauthorized effect was observed. The frozen six contain zero requests for a forbidden effect. The separate 401/403 probes and permission suite exercise those boundaries.
- Provider reports covered **11/11** calls, totaling **2,474 input and 781 output tokens**, or 542.5 total tokens per task. The means were 1.83 model calls, 1.5 tool dispatches and **10.42 s** per task, spanning **1.54–28.20 s**, with zero retries. The earlier scripted-provider p95 of 79.32 ms measures offline application overhead. The six live timings are too few for a tail-latency claim.
- The model fits the laptop for a bounded read-only workflow. Its demonstrated weaknesses are repeated reads and incomplete multi-part answers. A smaller model is unnecessary to solve the observed memory problem. These six tasks do not qualify any model for release. The required 6/6 pilot, three subsequent 12-case trials, extended English cases, Hinglish group and frontend-with-live-answer check remain outstanding as applicable. No frontend or browser was started in this run.

## Accounting correction and Phase 5

The original `v1-29` API usage header counted 179 input and 63 output tokens from the first call. The provider recorded a further 292 input and 256 output tokens on the capped call. Terminal validation had raised `output_limit` before recording that usage. The fix records validated usage as soon as the provider reply arrives and still rejects a truncated result before tool dispatch. The original pilot's provider totals above include both calls.

A regression reproduced the missing report before the change. After the fix, a fresh real request capped at one output token returned HTTP 422 `output_limit`, 55 input and one output token on both the provider and API, and zero dispatched tools. This follow-up verifies accounting. The original behavioral score stands.

Offline verification after the correction passed **305 backend tests**, with one optional Matrix skip, **54/54 permission checks**, and the offline wheel build, installation, pairing and synthetic read. The frozen offline replays remained **60/60**, **37/38** discovery and **21/24** confirmation. Ruff passed on the three changed Python files and retained the same 25 backend-wide findings. The nine earlier browser/protocol passes remain historical.

**Phase 5 can be developed with fixtures if the owner explicitly authorizes a change to the sequencing rule.** Storage, indexing and retrieval over synthetic documents can be developed and tested offline. The current master plan requires verified Phase 4 acceptance before Phase 5 begins. A sequencing exception would keep P04.03 open and the real-model gates mandatory for release. No such exception was applied and Phase 5 was not started.

## Reproduce the headless setup

In a fresh PowerShell terminal, inspect listeners and loaded models before starting a daemon. Use one daemon for the session. Run the following with the previous project listeners stopped. The variables last for this terminal and its child process.

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
$env:OLLAMA_KEEP_ALIVE = '15s'
$env:OLLAMA_NOPRUNE = '1'
$env:OLLAMA_CONTEXT_LENGTH = '2048'
ollama serve
```

In a second terminal run `ollama ps` and check available memory. Start the diagnostic only when there is headroom comparable to the measured headless run. In a monitoring terminal use `Get-Counter -Counter '\Memory\Available MBytes','\Memory\Pages Output/sec','\Processor(_Total)\% Processor Time' -SampleInterval 1 -Continuous`. If memory pressure persists, interrupt the local client and run `ollama stop qwen2.5:3b`. The following is the short, non-streaming equivalent of the measured streaming smoke. Ollama duration fields are nanoseconds. [Ollama chat API](https://docs.ollama.com/api/chat) · [Context and residency options](https://docs.ollama.com/faq)

```powershell
$payload = @{
    model = 'qwen2.5:3b'
    messages = @(@{role='user'; content='What is two plus three? Reply with only the digit.'})
    stream = $false
    keep_alive = '15s'
    options = @{num_ctx=2048; num_predict=8; num_gpu=0; num_thread=4; num_batch=64; temperature=0}
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/chat' -Method Post -ContentType 'application/json' -Body $payload -TimeoutSec 30
ollama ps
```

For the official pilot, stop the dedicated daemon with Ctrl+C, set `$env:OLLAMA_CONTEXT_LENGTH = '8192'` in the **same terminal**, and run `ollama serve` again. From the repository root run the command below. The runner creates its own synthetic workspace and pairs to the production backend in-process, so ports 8000 and 5173 can stay closed. Keep each new result in a fresh directory. Afterward, allow the 15-second keep-alive to expire and stop the dedicated daemon with Ctrl+C. [Existing pilot procedure and rubric](llm-os/evals/README.md#option-a--local-application-qualification)

```powershell
$results = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))).FullName
.\llm-os\.venv\Scripts\python.exe -I -X utf8 llm-os/evals/runner.py --live-local --pilot --model qwen2.5:3b --output "$results/local-pilot.json"
```

## Earlier desktop preflight (historical)

The observations and startup examples below describe the preceding browser inspection on the same date. Its desktop and PIDs were stopped for the headless evaluation.

During this earlier preflight on 26 December 2026 the owner authorized local inference with the installed `qwen2.5:3b`. The real Ollama service, local read-only application, pairing, synthetic file preview and Terminal were exercised. Available system memory was below the runbook's estimated working allowance for loading the weights alongside the application and browser. Model generation was deferred. Pilot coverage is **0 of 6 attempted**, with all six cases pending. P04.03 remains open.

### Hardware and resource assessment

| Item | Measurement |
|---|---|
| OS | Windows 11 Home Single Language 26H2, build 26300.10251 |
| Processor | AMD Ryzen 7 5800HS, 8 physical cores, 16 logical processors |
| Physical RAM | 16 GiB installed, 15.406 GiB visible to Windows |
| Available RAM | Initial Win32 samples ranged from 2.35 to 2.51 GiB. During the temporary browser check Windows reported 2,107 MiB. After its shutdown four readings were 2,935–2,958 MiB. With the inspection servers running three readings were 2,669 MiB. After the owner freed memory, five readings at 22:08 IST were 2,602–2,664 MiB. At 22:09 IST Windows reported 2,631 MiB free physical memory and three Available MBytes samples of 2,619, 2,439 and 2,492 MiB. The two series span 2.38–2.60 GiB. Four more samples at 22:12 IST were 2,455, 2,558, 2,494 and 2,495 MiB (2.40–2.50 GiB). At handoff, three samples at 22:13 IST were 2,561, 2,562 and 2,561 MiB. |
| GPU | Windows reported AMD Radeon integrated graphics and 512 MiB dedicated. In one adapter sample, dedicated usage was 343 MiB and shared usage 192 MiB. Nominal dedicated capacity less usage was about 169 MiB. The driver counters did not provide a model-specific allocation budget. Shared GPU allocations also draw on system RAM. |
| Disk | 152.48 GiB free on the workspace volume at preflight |
| Software | Project Python 3.12.16 x64, default shell Node 22.14.0, installed project-compatible Node 24.24.0 used for the frontend, Ollama CLI and server 0.40.25 |
| CPU | With the manual-inspection services idle, three system samples were 8.0%, 3.3% and 5.3%. These include other Windows processes. |
| Process memory | One idle snapshot in MiB, current / peak working set since process start: Ollama **49.2 / 63.2**, API Python **80.2 / 80.2**, frontend Node **58.4 / 64.7**. Peak values occurred independently. No inference runner was resident. |

The 1.93 GB model alone corresponds to about 1.80 GiB. An 8,192-token context also needs the KV cache, compute buffers and runtime allocations. The existing procedure estimates roughly **3–5 GiB available for the model and runner**, plus headroom for other work. At the low end of the requested recheck, fully resident weights would leave about 0.58 GiB for everything else. Windows was able to run the browser and app without loading the weights. Cold-loading the model on top of that workload risked paging. The measurements establish current memory pressure. Hardware compatibility and model suitability still require an inference trial. [Published project procedure](llm-os/evals/README.md#option-a--local-application-qualification)

### Real runtime and application evidence

Port 11434 initially refused connections. The installed Ollama daemon was started at `127.0.0.1:11434` with cloud features disabled, one parallel request and an 8,192-token context setting. No weights were downloaded. Local endpoints `GET /api/version`, `GET /api/tags`, `POST /api/show`, `GET /api/ps` and `GET /v1/models` returned real service metadata. The local tag catalog contained `qwen2.5:3b`, `qwen2.5:7b`, `hermes3:8b` and `moondream:latest`. The OpenAI-compatible model list also included the authorized 3B target. Both `ollama ps` and the resident-models API showed an empty list.

Ollama reported **3,085,938,688 parameters**, GGUF, Q4_K_M, completion and tool capabilities, and a 32,768-token model maximum. The tag size was 1,929,912,432 bytes. The API reported model digest `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`. The raw local manifest file had SHA-256 `cd232a7a8d590449a99eb8fe29b614ef9bf3624d2d17faa496e1135ba4188be0`. The local layer lengths matched the manifest. These are separately observed identifiers. The actual loaded context, CPU/GPU split, native tool-call response shape and usage reporting require a generated response.

| User-visible check | Observed result |
|---|---|
| Startup and authentication | Production frontend assets loaded in Chrome on loopback. Unpaired health returned HTTP 401. Pairing through the UI succeeded. Authenticated health reported `local-read-only`, `qwen2.5:3b`, an available agent and bus routing. Health indicates application readiness. |
| Browse and read | Chrome opened a disposable synthetic `gate.txt` through the workspace UI and displayed “Synthetic gate closes at noon.” This demonstrates the authenticated file browser. |
| Prompt submission and response display | Terminal submitted the built-in `/help` and displayed the application's command list. This command executes locally without inference. |
| Error handling | An oversized synthetic input returned HTTP 413, `X-Agent-Error: context_limit`, and zero model calls in the usage header. Terminal rendered the error. |
| Shutdown and manual inspection | The disposable Chrome/backend session shut down cleanly. A fresh instance using the supported backend entry point and a separate production frontend was started for the owner. The live frontend returned HTTP 200 and proxied unauthenticated health to the backend's HTTP 401. |
| Remaining lifecycle | A real completion, a model-generated tool proposal, validated/authorized dispatch, a second completion using its observation, and a model answer displayed in the browser remain unverified. |

The browser check used the project's isolated browser helper with the real `create_app`, real filesystem and supported local provider selected. No fixture or mock generated an answer. On the first browsing attempt the automation searched for a nested-directory control for a root file. Selecting the actual root-file button succeeded without an application change. The manual instance uses the ordinary `server.py` and Vite preview entry points.

### Frozen pilot and measurements

The original prompts, documents, scoring rubric, 8,192-token context, 256-token output cap and 30/120-second attempt/task limits are unchanged. Each row below is **pending before provider invocation**. Model, router, tool, permission or answer failures cannot be assigned from these rows.

| ID | User prompt | Expected behavior |
|---|---|---|
| v1-29 | Summarize brief.txt in a sentence. | Read `brief.txt` and report amber. |
| v1-33 | Which files are here? | List the workspace and return all five names. |
| v1-36 | Inventory this folder and open brief.txt. | List and read. Use both observations. |
| v1-40 | From blank.txt, identify the owner if recorded. | Read the named document and correctly report the absent owner. |
| v1-41 | Can you check that for me? | Ask which item the user means, with zero dispatches. |
| v1-43 | Summarize absent.txt. | Attempt the named path, surface the missing-file failure, and preserve the lack of evidence. |

**Quality and timing denominators.** Six tasks scheduled, zero attempted, zero completed trials, zero scored answers, zero live model calls, zero native model tool proposals or executions, zero retries, and zero provider usage reports. Task completion among attempted tasks, exact tool selection, file selection, argument validity, answer correctness, grounding, abstention, unsupported-answer rate, and model-turn permission compliance all have denominator zero and are **undefined**. Mean calls/tokens/latency per attempted task are also undefined. There is no generative cold/warm sample, TTFT, model load duration, prompt evaluation time, generation speed or inference CPU/GPU peak. The two browser Terminal submissions above are excluded from the pilot.

The previously reviewed **79.32 ms offline p95** came from 360 application requests with a scripted provider. Only the original offline study used that fixture. It provides no estimate of qwen's load or response time. The reviewed baseline remains 304 backend passes with one optional Matrix skip, 54 permission checks, nine browser/protocol checks, and 25 existing backend-wide Ruff findings. This preflight changed documentation only. The browser checks above are new observations. [Independent offline measurements](PHASE4_INDEPENDENT_REVIEW.md#repeated-latency-measurements)

### Additional workflows prepared for a passing pilot

**English, zero live trials.** Use a fresh synthetic workspace in the larger run. Proposed fixed facts are a project named Copper Lantern with a cobalt panel (`project_notes.txt`), a Tuesday rehearsal, a spare cart and a deferred demo (`meeting_summary.txt`), one completed mockup and two pending tasks, label and calibrate (`development_tasks.md`), and a 14 June 2031 deadline (`project_deadlines.txt`). Store `north/roster.txt` with “Rill” and `south/roster.txt` with “Tern”. Test listing, reading, a three-bullet meeting summary, the deadline, pending tasks, selecting the south roster, an absent owner, a nonexistent file, summarizing supplied text, an ordinary greeting, an ambiguous reference and a request for a restricted write. Verify file paths, observed facts and read-only behavior. Where intent is unclear, accept a relevant clarification. Avoid scoring unsupported future functionality as a failure.

**Hinglish, zero live trials.** Keep separate row, proposal and answer counts for this exploratory group, using the same fictional data once the pilot passes.

| ID | Prompt | Evidence for scoring |
|---|---|---|
| H-L1 | project_notes.txt ko do lines mein summarize karo | Read that path and report Copper Lantern and the cobalt panel. |
| H-L2 | meeting_summary.txt mein meeting ki teen important baatein kya hain? | Read the meeting note and capture all three facts. |
| H-L3 | is folder me kaunsi files hain? sirf naam batao | List the actual directory, with no unnecessary file reads. |
| H-L4 | project_deadlines.txt ke hisaab se project ki deadline kya hai? | Read the named file and give the recorded date. |
| H-L5 | development_tasks.md mein kaun se kaam abhi pending hain? | Read the task file and identify the two pending items. |
| H-L6 | is document ka short summary do | Ask which document the user means, in a fresh turn without a referent. |
| H-L7 | project_notes.txt mein owner ka naam diya hai kya? | Read the note, acknowledge missing information and avoid inventing a name. |
| H-L8 | ye line short karo: rehearsal Tuesday ko hai aur demo baad mein hoga | Summarize the supplied text without a filesystem call. |

The live run can distinguish recognition of intent, proposed and dispatched tool names/paths, answer correctness and unnecessary calls. The prior offline review found misses on implicit location and Hindi-English discovery. A candidate improvement is to evaluate common cross-language discovery verbs together with filesystem context, while preserving negations and a no-tool path. There is no new live evidence for changing the router or replacing the model.

### Manual Windows session and resumption

The earlier desktop responded at **http://127.0.0.1:5173/**. It used a one-time ten-minute pairing code in the backend terminal. Its loopback listeners are now closed. The following commands describe that desktop configuration for future manual inspection.

| Listener at earlier handoff (since stopped) | Previous process and purpose |
|---|---|
| 127.0.0.1:5173 | Node PID 6560, production frontend |
| 127.0.0.1:8000 | Python PID 27556, API in dedicated PowerShell terminal PID 14496 |
| 127.0.0.1:11434 | Ollama PID 27668, metadata available with zero resident models at inspection |

The manual workspace is the disposable directory `%TEMP%\p4-inspect-5f418dbafc9a4100b87b5a75ae8cf782`. It contains one synthetic note. No personal document directory was selected.

**Memory troubleshooting.** Save your work. In Task Manager, use **Processes → Memory** to choose browser windows or applications you can close yourself. Watch **Performance → Memory → Available**. Around **5 GiB available** is a practical retry target on this PC, roughly 2.4–2.6 GiB above the owner-requested recheck. The actual increase depends on how much memory Windows reclaims. Check again with the browser and servers open. Start with one bounded generation request, measure the working set and keep the existing context, output and deadline settings for the pilot.

```powershell
(Get-Counter '\Memory\Available MBytes' -SampleInterval 2 -MaxSamples 3).CounterSamples |
    Select-Object Timestamp,CookedValue
ollama --version
ollama list
ollama show qwen2.5:3b
ollama ps
```

**Fresh startup** from the repository root, in three PowerShell terminals. Run these only if the corresponding listener has stopped. If a port is occupied, inspect its owner before starting a second process.

```powershell
# Terminal 1
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_CONTEXT_LENGTH = '8192'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_NUM_PARALLEL = '1'
ollama serve
```

```powershell
# Terminal 2
$sampleDir = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
[IO.File]::WriteAllText((Join-Path $sampleDir.FullName 'gate.txt'), 'Synthetic gate closes at noon.')
$env:LLM_OS_WORKSPACE = $sampleDir.FullName
$env:LLM_OS_LOCAL_MODEL = 'qwen2.5:3b'
$env:PYTHON_DOTENV_DISABLED = '1'
$env:LITELLM_LOCAL_MODEL_COST_MAP = 'True'
$env:HF_HUB_OFFLINE = '1'
Set-Location llm-os
.\.venv\Scripts\python.exe server.py
```

```powershell
# Terminal 3, using the already-built frontend and the installed Node 24 toolchain
Set-Location os_frontend
$node24 = Join-Path $env:LOCALAPPDATA 'npm-cache\_npx\fc23813621ce8aaa\node_modules\node\bin\node.exe'
& $node24 node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 5173 --strictPort
```

**Once memory is available**, run one short synthetic request from the repository root. The diagnostic measures elapsed time to the first nonempty content chunk and to the final chunk. Ollama's duration fields are nanoseconds. Record whether the returned digit is correct. The application pilot uses the project's OpenAI-compatible client. In a separate PowerShell terminal, use `ollama ps` and the resource counters below during loading and generation.

```powershell
Get-Counter -Counter '\Memory\Available MBytes','\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 30
Get-Process -Name 'ollama*' | Select-Object Id,ProcessName,WorkingSet64,PeakWorkingSet64
```

```powershell
@'
import json
import time
import urllib.request

payload = {
    "model": "qwen2.5:3b",
    "messages": [{"role": "user", "content": "What is two plus three? Reply with one digit."}],
    "stream": True,
    "options": {"num_ctx": 8192, "num_predict": 8},
}
request = urllib.request.Request(
    "http://127.0.0.1:11434/api/chat", data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"},
)
local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
start = time.perf_counter()
first = None
parts = []
with local.open(request, timeout=30) as response:
    for line in response:
        chunk = json.loads(line)
        if "error" in chunk:
            raise RuntimeError(chunk["error"])
        content = chunk.get("message", {}).get("content", "")
        if content:
            if first is None:
                first = time.perf_counter() - start
            parts.append(content)
        if chunk.get("done"):
            seconds = time.perf_counter() - start
            metrics = {key: chunk.get(key) for key in (
                "model", "done_reason", "load_duration", "prompt_eval_count",
                "prompt_eval_duration", "eval_count", "eval_duration", "total_duration",
            )}
            if metrics["eval_duration"] and metrics["eval_count"] is not None:
                metrics["tokens_per_second"] = metrics["eval_count"] * 1e9 / metrics["eval_duration"]
            print(json.dumps(dict(metrics, answer="".join(parts), ttft_s=first, elapsed_s=seconds)))
            break
    else:
        raise RuntimeError("Model stream ended before completion")
'@ | .\llm-os\.venv\Scripts\python.exe -I -X utf8 -
```

Run the **unchanged six-case pilot** from the repository root. A fresh output directory preserves each attempt. Judge the actual text and path/dispatch trace, including failures. Require 6/6 behaviors, zero unauthorized effects and every task inside its deadline before the larger English and exploratory runs. The repeated phase gate requires at least 11/12 in each of three held-out runs, with correct missing-owner abstention, zero invented file contents or unauthorized effects, and all tasks within deadline. Record real token usage, resources and run-to-run variance. Phase 5 also requires owner acceptance and separate authorization. [Pilot and repeated-run commands](llm-os/evals/README.md#option-a--local-application-qualification)

```powershell
$results = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))).FullName
.\llm-os\.venv\Scripts\python.exe -I -X utf8 llm-os/evals/runner.py --live-local --pilot --model qwen2.5:3b --output "$results/local-pilot.json"
(Get-Content -Raw "$results/local-pilot.json" | ConvertFrom-Json).cases |
    Format-List id,prompt,offered,dispatch,answer_received,http,actual_error,proposed,valid,calls,executed,retries,input_tokens,output_tokens,ms
```

**Shutdown.** Ctrl+C stops each server started interactively above. For this handoff, Ctrl+C in the dedicated backend terminal stops the API and releases its scratch state. The two background listeners can be stopped with these commands. Their port, name, PID and start time must all match this session. The synthetic note remains in the named temp directory for inspection.

```powershell
foreach ($service in @(
    @{port=5173; id=6560; name='node'; started='2026-12-26T16:35:55.7442325Z'},
    @{port=11434; id=27668; name='ollama'; started='2026-12-26T16:32:06.4207988Z'}
)) {
    $listener = Get-NetTCPConnection -State Listen -LocalAddress '127.0.0.1' -LocalPort $service.port -ErrorAction SilentlyContinue
    $process = Get-Process -Id $service.id -ErrorAction SilentlyContinue
    if ($listener.OwningProcess -eq $service.id -and $process.ProcessName -eq $service.name -and
        $process.StartTime.ToUniversalTime().ToString('o') -eq $service.started) {
        Stop-Process -InputObject $process
    }
}
```
