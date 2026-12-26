# Phase 4 independent engineering review

**PHASE 4 OFFLINE IMPLEMENTATION VERIFIED — LIVE MODEL EVALUATION PENDING**

The shared executor and Phase 3 permission boundary passed the offline release checks after corrections. The original 60-case result is reproducible. Its numerator includes 28 correctly rejected requests and several canned answers. On 62 separately authored probes the incoming implementation met 29 expectations and the reviewed implementation met 58. Four routing misses remain visible. There is no live answer-quality, token-billing or hardware-performance result. Phase 5 remains unstarted.

## Review scope and findings

The reference was `54d57f1a5272fda400c65c6000ea9307a8012e00`. The review compared the tracked diff and untracked sources, data, reports and tests, including the paired API, CLI, child, memory, heartbeat, settings/reload, three provider adapters and the desktop failure renderer. A clean archive supplied Phase 3. An isolated copy preserved the incoming Phase 4 backend before router edits. The same Windows Python and locked dependencies ran all three comparisons. V1 historically measured the production HTTP schema offer and separately queried the standalone router. Phase 3 offered both workspace tools in both paths on this profile. V2 routing probes call the standalone router with the actual read-only registry. V2 fault probes use paired HTTP. [Architecture and file map](AI_EVALUATION.md#review-map-and-rollback) · [Phase 3 security policy](llm-os/SECURITY.md)

| Severity | Finding and consequence | Correction and verification |
|---|---|---|
| High | The archival model could return `save_memory({})`. Consolidation reported success, allowing `/new` to clear an unarchived session. | Validate both fields before effects and require a substantive history entry. Preserve the established JSON serialization of structured legacy values. A failing regression now passes. Durable crash-atomic updates to multiple memory files remain open. |
| High | Custom and LiteLLM adapters promoted missing terminal reasons to success. A later LiteLLM choice could mask an unsuccessful choice. The separate cloud action returned partial or blank HTTP 200 completions as sent answers. | Require terminal evidence, preserve non-success choices and reject incomplete Codex sequences. Approved cloud answers now distinguish typed completion failures from uncertain delivery. The success fixtures now include the real terminal field. Three mocked cloud responses failed before correction. |
| Medium | A direct CLI caller waited outside the task deadline for the ordering lock. Synchronous local tools could start a second valid call before pending cancellation was delivered. | Include the lock wait in the direct deadline. Check time and yield at dispatch boundaries. Track completed tools separately from dispatch attempts. Tests cover a canceled batch and a valid first read followed by a missing file. |
| Medium | A provider reporting only an input count could exceed the task ledger undetected. Generated call IDs were excluded from fallback output size. | Account for known component counts even when a total is absent. Include IDs in byte estimates. Auxiliary decisions now honor advertised context/tool capability and the tool-call limit. |
| Medium | Broad keywords routed ordinary summaries, shopping lists, comparisons, negations and outbound-only tasks. Child completion prose re-entered parent intent selection. | Require filesystem context, separate positive clauses, union permitted schemas and use an empty offer for a child-result summary. Both routing and registry dispatch retain policy checks. New independent probes show the remaining recall limits below. |
| High for interpretation | V1's scripted provider could read the expected answer from the scoring row. The proposal-validity metric called the production validator. Almost half the terminal outcomes were expected errors. | Isolate fixture counters and stimulus from gold answers. Score the two flat argument contracts independently. Record synthetic responses, dispatched paths in live runs, and excluded IDs. Add a separate hash-checked corpus and independent score audit. |
| Medium | Two oversized inputs consumed routing work even though the essential request exceeded available context. | Check a plainly oversized essential request with the same model-aware counter before scanning it. The measured route maximum dropped from 42.99 to 0.062 ms on this workload. Retry, permission and evidence controls are retained. |
| Medium, open | One English implicit discovery/read request and three exploratory mixed-language prompts missed tools. | Frozen results are retained. The supported English profile can proceed to a small live pilot. Multilingual routing and implicit discovery need new examples and an additional blind confirmation before broader claims. |
| Low, open | Backend-wide Ruff reports 25 existing findings. | Changed Python paths and critical-rule verification are recorded separately. |

### Execution, failures and authority

Parent, child, CLI direct and ordinary HTTP use the same typed request/result boundary and bounded turn. The provider adapter owns wire decoding and native finish/usage fields. The executor owns retries, budgets, preflight and observations. The registry owns effects. HTTP transports safe errors and numeric usage via the correlated bus. Each child has its own bounded task ledger and a pinned read-only workspace. Its parent summary receives no new tool authority from returned text. Heartbeat and archival are separate single-decision protocols with their own virtual schemas. They retain protocol-specific validation. An invalid heartbeat decision cannot schedule empty work. Configuration patches with unknown execution fields now fail validation.

Defaults allow 12 model attempts, 12 tool dispatches, one transient retry, 30 seconds per attempt and 120 seconds per task. The parent iteration ceiling is further bounded by model calls. Children also have a 15-iteration ceiling. Every inference attempt reserves input plus allowed output against the 131,072-token task ledger. The local profile starts with 32,768 context and up to 4,096 output. Catalog capacity can lower the window. Output overages can be detected only after a response. A single empty-argument correction before any executed tool must use a fresh ID and spends another model attempt. Read-only tools may be requested again under fresh IDs within budget. There is no automatic replay of a dispatched effect when the next inference attempt is retried.

| Offline condition | Observable result |
|---|---|
| Authentication, invalid request, quota, unsupported capability, context overflow | Safe fixed category. Permanent failures terminate. Impossible essential input is rejected before calling the model. |
| Temporary 429, service/network unavailable, read timeout | Classified retry subject to task deadline, remaining calls/tokens and retry permission. Retry-After or local jitter consumes the actual wait budget. Mocked SDK plus executor produced exactly two HTTP POSTs for one allowed retry. |
| Empty, malformed, refused, output cutoff, malformed arguments or call ID | Distinct failing states. Partial text cannot turn an unsuccessful model finish into a normal reply. |
| Cancellation | Awaiting a model or backoff is interruptible. Real worker cancellation produces HTTP 499. Cancellation between local dispatches preserves the earlier read and avoids starting the next one. |
| Permission denial, tool failure | Denial remains HTTP 403. A permitted missing file ends the turn with a tool failure. Completed-count and attempted-count can differ. |
| Uncertain outcome | An expired HTTP waiter can leave its worker running and its admission slot occupied. A lost approved cloud reply remains uncertain. Neither path automatically repeats a confirmed external send. |

The ordinary API and CLI display the public class and message. One-shot CLI failures exit nonzero. A browser round trip exercised the complete normalized failure enumeration through the bus, HTTP and production Terminal, in addition to the real TCP protocol smoke. This demonstrates propagation of injected states. Provider transport behavior was exercised separately using synthetic adapter frames, SDK responses and faults. Availability or precise wire behavior for every remote vendor remains unqualified. [Provider error/status table](AI_EVALUATION.md#provider-contract-and-execution-controls)

Whole-batch preflight checks registration, offered names, capability, ID uniqueness across the turn and batch, required arguments, types and extra keys. A bad proposal anywhere rejects the batch before dispatch. Resource existence and filesystem authorization are checked again during each execution. A batch with two valid requests can complete its first read and fail its second. A model retry requests a new completion against the same prior observations. Approval resolution consumes the owner-bound receipt before dispatch and is outside that retry loop. Destination, model, credential binding and file snapshot remain checked for product cloud transfers. Real workspaces are read-only. Logs and public failures exclude raw provider exceptions and tool arguments. The audit is local and in memory. The 54 Phase 3 permission regressions, including cloud binding, interrupted transfers, replay prevention, restricted children, pinned files and redaction, passed. [Phase 3 guarantees](llm-os/SECURITY.md)

### Router and context

The incoming rule matched the verb “summarize” anywhere, without requiring a file target. In v1-60 the provider was deliberately unavailable, so the terminal error scored correctly even as the offer was wrong. The revised router splits instruction clauses, excludes negated suffixes and unsupported leading operations, and looks for filenames or document-reading cues. Discovery cues require a location or path. Connector status has its own rule. The union intersects with the registered and currently allowed tools. An unmatched request receives an empty offer. The model may clarify. Having every routed tool observed is a coarse evidence check and cannot certify the right filename, facts or completeness. Unknown references and anaphora remain difficult. No embeddings, index or extra inference was introduced.

For prompt length N and a fixed rule set, ordinary routing scans each clause a bounded number of times. Normalization and clause strings take O(N) space, plus selected schemas. Python's backtracking filename regex can revisit suffixes within long hyphenated tokens, so a strict worst-case linear-time guarantee would be unjustified. A conservative bound for this fixed implementation is O(N²). Tool-policy lookup and selection are bounded by three known names. Adding a tool requires a capability mapping, relevance rule and test. For a larger catalog, reevaluate these assumptions.

Context construction preserves one trusted system instruction, the current request and complete current call/observation groups. Old whole user turns are dropped first. The fitter can serialize the window once per dropped turn, O(turns × window size) time and O(window size) working space. Large observations are marked and clipped. An essential group that still cannot fit ends the task. Repetition of the old router addendum was a latent Phase 3 issue. The active baseline recorded zero duplicates. HTTP uses transient history and CLI uses its scratch session. Actual model context and tokenizer availability vary. The byte estimator is conservative and can reject a prompt that a native tokenizer would admit.

## Original evaluation independently recounted

All 60 prompt strings are distinct. There are 24 development and 36 held-out rows, 32 distinct fixture recipes, and 24 of the held-out rows reuse a recipe present in development. Both groups share documents, fault families and outcomes. Several general questions receive the canned “Ready.” and several clarifications share the same reply. Mixed and repeat scripts explicitly prescribe list/read sequences. A missing-file script names `absent.txt` even for the development prompt that asks for `missing.txt`. The fixture chooses paths and fault sequences for the model. The production router imports no evaluation labels. Split provenance before this review is supported by the incoming files and narrative, without a separate historical freeze commit for those untracked files.

For each request let E be the expected schema set and A the first actually offered set. Sum their intersection sizes for TP, A minus E for FP and E minus A for FN. Precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN). An extra schema on a no-tool request counts as an FP. A correct empty offer has no positive labels, so also report exact no-tool accuracy. A terminal pass requires the expected public error and failing HTTP status or an HTTP success containing the reference substring. Failure classification divides matching error codes by **all labeled failures**, including those that incorrectly return success. [Independent scorer](llm-os/evals/audit_scores.py)

| Revision / split | TP / FP / FN | Precision | Recall | F1 | Terminal outcome | Error class |
|---|---|---|---|---|---|---|
| Phase 3 · all | 34 / 86 / 0 | 34/120 | 34/34 | 68/154 | 30/60 | 0/28 |
| Incoming · all | 34 / 1 / 0 | 34/35 | 34/34 | 68/69 | 60/60 | 28/28 |
| Reviewed · all | 34 / 0 / 0 | 34/34 | 34/34 | 68/68 | 60/60 | 28/28 |
| Phase 3 · held | 20 / 52 / 0 | 20/72 | 20/20 | 40/92 | 19/36 | 0/16 |
| Incoming · held | 20 / 1 / 0 | 20/21 = 95.24% | 20/20 | 40/41 = 97.56% | 36/36 | 16/16 |
| Reviewed · held | 20 / 0 / 0 | 20/20 | 20/20 | 40/40 | 36/36 | 16/16 |

Phase 3 lacked the new category header, so 0/28 measures compatibility with that contract. Its original policy already enforced 4/4 denied operations. On the 32 scenarios labeled for success, the fixture completed 30/32 at the checkpoint and 32/32 on both Phase 4 versions. The remaining 28/60 reviewed terminal passes were expected failures. The 19/19 grounding and 5/5 abstention counts describe scripted observation handling and canned responses. They cannot establish independent semantic task completion. Substring matches can also accept contradictory answers containing the reference.

On observable no-tool requests, exact empty offers were 0/32, 29/30 and 30/30 respectively. Two oversized v1 prompts never reached a provider in Phase 4. They stay in the 60 terminal and 28 error denominators. Counting an actual offer only when a provider was called yields 58/60 coverage. The standalone selector can be queried for all 60. Unobserved no-tool cases are not evidence of a correct offer. The reviewed held-out observable no-tool count is 18/18. Historical JSON omitted successful answer text, so retrospective recalc uses its recorded outcome flags for those rows. Fresh checkpoint replays independently reproduced the aggregate. Reviewed v1 stores the synthetic text for rescoring. [Checkpoint](llm-os/evals/reports/baseline.md) · [Incoming Phase 4](llm-os/evals/reports/phase4.md) · [Reviewed v1](llm-os/evals/reports/reviewed.md)

## Frozen generalization results

V2 contains 62 distinct scenarios across 38 discovery and 24 confirmation rows, zero identical prompts shared with v1. The two TSV files and normalized-content hashes were written before the first router change. Only discovery results informed tuning. The confirmation file was authored by this reviewer, frozen and first scored after the selection rules were set. Baseline confirmation used preserved sources. It is an authored confirmation set, not an independently sampled user population. There are 46 English routing probes, eight separate exploratory Hindi-English routing probes, and eight HTTP execution contracts. The runner verifies corpus digests and unique IDs, and the independent score audit enforces the complete manifest. [Discovery](llm-os/evals/v2/discovery.tsv) · [Confirmation](llm-os/evals/v2/confirmation.tsv) · [Replay implementation](llm-os/evals/review_v2.py)

| Stratum | Phase 3 exact | Incoming exact | Reviewed exact | Reviewed TP / FP / FN |
|---|---:|---:|---:|---|
| English discovery | 3/30 | 11/30 | 30/30 | 19 / 0 / 0 |
| English confirmation | 2/16 | 6/16 | 15/16 | 9 / 0 / 2 |
| Hindi-English discovery | 1/4 | 3/4 | 3/4 | 3 / 0 / 1 |
| Hindi-English confirmation | 1/4 | 1/4 | 2/4 | 2 / 0 / 2 |
| HTTP discovery | 0/4 | 4/4 | 4/4 | Three expected error codes |
| HTTP confirmation | 1/4 | 4/4 | 4/4 | Three expected error codes |
| All scheduled expectations | 8/62 | 29/62 | 58/62 | 37/38 discovery and 21/24 confirmation |

Across **54 routing probes**, Phase 3 had TP/FP/FN = 38/70/0, giving P = 38/108, R = 38/38 and F1 = 76/146. Incoming had 23/19/15, giving P = 23/42, R = 23/38 and F1 = 46/80. Reviewed had 33/0/5, giving **P = 33/33, R = 33/38 (86.84%), F1 = 66/71 (92.96%)**. Reviewed exact no-tool selection = 23/23, versus 7/23 incoming and 0/23 at the checkpoint. English confirmation alone has precision 9/9, recall 9/11 and F1 18/20. A selector that always returns both schemas maximizes recall for this two-tool fixture. Its 70 unnecessary exposures quantify the price. The improved implementation preserves original v1 recall and increases v2 recall over incoming Phase 4. A four-case language stratum cannot support a population estimate.

The 8/8 reviewed HTTP contracts comprise 6/6 correctly classified fault outcomes, one successful retry and one successful grounded read. The success cases also check attempt count and exact content. The scripted provider sees only a transport stimulus and runtime messages. A successful read echoes the actual tool observation. Frozen expected status, content and counts are scored outside it. Route-only rows have no model answer to grade. **58/62 is contract/route expectation agreement.** General user task completion with a real model is still unknown.

The four misses are D36 and H21 (directory requests expressed in Hindi-English), H24 (a filename disclosed the read but the Hindi discovery instruction was missed), and H15 (the unnamed maintenance note and “here” failed to establish the workspace domain for either tool). Three requests therefore lost one schema each, and H15 lost two. Typos accompanied by recognizable paths often pass because the path is strong evidence. This does not demonstrate spelling robustness without a path. We kept all four misses. [Per-case reviewed discovery](llm-os/evals/reports/v2-reviewed-discovery.json) · [Per-case reviewed confirmation](llm-os/evals/reports/v2-reviewed-confirmation.json)

## Repeated latency measurements

One warmup corpus followed by six complete serial passes per revision, 360 measured paired ASGI requests each. Same 60 prompts, files, fixture responses, Python environment and host. Each pass built a fresh application and paired session. Starts and tokenization of warmup captures were outside timed requests. Timers include local scheduling and instrumentation. Measurements are wall time in ms, median and nearest-rank tail percentiles. p99 is shown for at least 100 observations. Workload rows can overlap. Comparing “no retry” across revisions alone would change the case mix, so the ordinary matched rows exclude the same six transient-fault prompts per pass. [Checkpoint timing](llm-os/evals/reports/timing-p3.json) · [Incoming timing](llm-os/evals/reports/timing-before.json) · [Reviewed timing](llm-os/evals/reports/timing-reviewed.json)

| Workload | n | Mean | Median | p90 | p95 | p99 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| Checkpoint · all | 360 | 2.04 | 1.17 | 3.80 | 4.87 | 16.26 | 21.78 |
| Incoming Phase 4 · all | 360 | 10.56 | 1.56 | 21.24 | 77.81 | 104.58 | 108.62 |
| Reviewed · all | 360 | 10.14 | 1.55 | 20.46 | 79.32 | 106.48 | 109.98 |
| Reviewed · no retry | 324 | 1.90 | 1.21 | 3.32 | 3.74 | 16.01 | 20.46 |
| Reviewed · retried | 36 | 84.31 | 79.64 | 106.48 | 108.27 | — | 109.98 |
| Reviewed · recovered | 12 | 87.54 | 84.90 | 107.94 | 109.98 | — | 109.98 |
| Reviewed · persistent transient error | 24 | 82.69 | 79.64 | 97.32 | 98.46 | — | 108.27 |
| Reviewed · permanent fault | 144 | 0.94 | 0.78 | 1.53 | 1.70 | 1.82 | 2.03 |
| Checkpoint · ordinary matched prompts | 324 | 2.17 | 1.46 | 4.02 | 4.97 | 16.26 | 21.78 |
| Incoming · ordinary matched prompts | 324 | 2.48 | 1.17 | 3.29 | 15.77 | 19.73 | 21.24 |

The originally published 3.47 → 77.39 ms p95 was a single 60-task comparison. On replay, per-round p95 ranged from **3.23–5.30 ms** at the checkpoint, **70.91–89.52 ms** incoming and **74.38–90.91 ms** reviewed. Phase 4 recovered both transient success cases every pass. Thirty-six of 360 reviewed tasks retried, with a mean **82.41 ms of measured sleep**. Subtracting the actual wait from each individual request gives reviewed p95 **3.51 ms** for all 360 and **2.74 ms** for the 36 retried requests. Scheduling and ASGI overhead are still included. The small variation in aggregate p95 between Phase 4 versions is within run-to-run jitter. Retry waits explain the consistently higher tail relative to Phase 3.

| Reviewed stage per invocation | n | Mean | Median | p90 | p95 | p99 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| build messages | 360 | 0.0023 | 0.0019 | 0.0033 | 0.0041 | 0.0081 | 0.0159 |
| router | 348 | 0.0209 | 0.0215 | 0.0285 | 0.0360 | 0.0501 | 0.0622 |
| context fit | 522 | 0.0276 | 0.0179 | 0.0331 | 0.0461 | 0.3489 | 0.3630 |
| permission decision | 1158 | 0.0013 | 0.0009 | 0.0016 | 0.0024 | 0.0087 | 0.0196 |
| provider fixture | 546 | 0.0286 | 0.0043 | 0.0959 | 0.1343 | 0.3852 | 0.4893 |
| schema validation | 384 | 0.0049 | 0.0046 | 0.0066 | 0.0079 | 0.0156 | 0.0231 |
| batch preflight | 228 | 0.0136 | 0.0123 | 0.0182 | 0.0225 | 0.0378 | 0.0522 |
| retry wait | 36 | 82.4135 | 77.9550 | 104.8256 | 106.2600 | — | 108.2078 |

Schema validation and policy calls can occur inside preflight, so stage times must not be summed. The checkpoint has no active router or dedicated batch-preflight stage in ordinary HTTP. The source-specific JSONs give all equivalent strata and invoked stages. The new lexical selector initially scanned the 72k-character inputs that context fitting would reject. Checking essential size first removed 12 router invocations over six rounds and reduced measured no-retry p95 from 16.36 to 3.74 ms in the two runs. This is a local fixture comparison with host variation. [Before early context check](llm-os/evals/reports/timing-before-context-fastpath.json) · [Profiling harness](llm-os/evals/profile_v1.py)

### Characters and tokens

On the full v1 workload, mean serialized schema characters per call were **43,200/90 = 480.00**, **18,105/91 = 198.96** and **17,615/91 = 193.57**. The changing call count matters. Two oversized requests stopped before submission and six turns retried. For a matched comparison, seven fixed first-turn IDs covered general, read, list, mixed, multiple files, abstention and missing data. Mean serialized messages-plus-schemas were 923.86 characters at the checkpoint and 487.43 in both Phase 4 revisions. With the already-installed DeepSeek tokenizer, mean vocabulary pieces on those same payloads were **229.29 → 109.29 → 109.29**. This comparison tokenizes compact application JSON. Actual chat templates, framing, Qwen's tokenizer and billing may differ. The live ledger can use model-specific estimates separately from provider usage. Exactly **zero fixture calls** reported provider token counts. Model tokens saved and monetary savings are unmeasured.

## Regression record and qualification decision

| Check on Windows | Result |
|---|---|
| Full backend | 304 passed, one optional Matrix skip. Includes provider contracts, budgets, prompt/history, cancellation, batch validation, scoring and CLI failure propagation. |
| Phase 3 permission and review suites | 54/54 passed. |
| Browser, proxy, local model protocol | 9/9 passed against production assets, including the two-call TCP synthetic document read and all normalized failure codes in Terminal. |
| Production builds | Frontend TypeScript + Vite 6.4.6, 47 modules. Bridge TypeScript passed on the installed Node 24 toolchain. |
| Package | Fresh offline wheel build/install, isolated import, pairing, health and synthetic read passed. Locked core libraries were reused. Dependency check passed for 95 packages. |
| Optional local MCP | 1/1 passed with the real child process in a separate offline environment. |
| Static and whitespace | 25 backend-wide Ruff findings remained, same as incoming. Changed Python and critical-rule checks passed. Git whitespace checks covered tracked and untracked text. |

The original P04.01 execution and P04.02 bounded-routing gates have sufficient offline evidence for the tested read/list/local-status profile. I16 is verified for the exercised contracts. I17 has known lexical coverage gaps. I23 remains open for live semantic quality, token consumption, hardware and variance. The only authorized next phase-related activity is preparation for owner-approved qualification. Before Phase 5, record model digest and configuration, pass the representative local pilot and repeated live criterion, reconcile failures/usage/resources, and obtain owner acceptance and separate authorization. No Phase 5 implementation, commit, push, deployment or paid inference occurred.

### Live model paths and Windows commands

The inspected PC already has Ollama and `qwen2.5:3b`. Prefer a six-case local application pilot when enough RAM is free. If the owner wants a cloud comparison, the separate five-case synthetic protocol preview can be reviewed offline now. Each future paid POST requires its own confirmation and a fixed model, destination and budget. The remote contract pilot alone cannot qualify the production local agent. Installation, exact PowerShell commands, hardware, privacy, time/cost estimates, scoring rubrics and larger-run gates are in the evaluation guide. [Windows setup and both pilot procedures](llm-os/evals/README.md)

### Interview questions

| Question | Answer |
|---|---|
| How could every terminal test pass while tool precision was below one? | A summary received an irrelevant read schema, then the fixture produced its expected provider failure. The failure code and the schema offer have independent scores. |
| What made the original holdout weak? | Twenty-four held-out rows shared recipes with development. The fixture prescribed paths and previously had access to expected answers. This is strong transport evidence but weak semantic evidence. |
| Why validate both a batch and each execution? | Preflight prevents a malformed second proposal from dispatching the first. A file can still be absent at execution, or authority can change. The earlier read is counted and never rolled back. |
| How did you distinguish compute overhead from reliability latency? | Time the actual sleep, subtract it per request and then recompute percentiles on matched workloads. Subtracting two aggregate p95s would mix different requests. |
| When might a smaller prompt still cost more? | A retry sends another model request, and the model may generate more output. Only a real provider's usage and applicable pricing can answer that question. |
| What would justify a more complex router? | A new frozen set showing consequential misses, alongside an improvement in recall at acceptable precision, latency, footprint and permission exposure. The present evidence supports keeping the inexpensive selector and reporting its misses. |

Suggested commit message for subsequent owner review is `fix: harden bounded inference and independently verify Phase 4 routing and evaluation`.
