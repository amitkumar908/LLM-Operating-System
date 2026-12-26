# Phase 4 engineering and evaluation report

**Historical offline review decision · PHASE 4 OFFLINE IMPLEMENTATION VERIFIED — LIVE MODEL EVALUATION PENDING**

The reviewed implementation passed 60/60 original terminal expectations, with 20/20 held-out tool precision and 20/20 recall. In 62 separately frozen probes it met 37/38 discovery and 21/24 confirmation expectations. Across 54 independent routing probes precision was 33/33 and recall was 33/38. Four retained misses and the fixture's inability to establish model answer quality limit these claims. The full backend had 304 passes and one optional skip. [Independent assessment, formulas, severity and regression evidence](PHASE4_INDEPENDENT_REVIEW.md)

On six repeated runs, reviewed HTTP p95 was 79.32 ms overall, 3.74 ms without retries and 3.51 ms after subtracting measured wait per request across all cases. Mean schema characters were 480.00 at the checkpoint, 198.96 incoming and 193.57 reviewed. The matched-prompt comparison uses a bundled tokenizer and reports its vocabulary pieces separately from actual provider usage. [Timing and token evidence](PHASE4_INDEPENDENT_REVIEW.md#repeated-latency-measurements)

The sections below preserve the original implementation study and its historical measurements. Updated behavior, corrections, live pilot commands and acceptance criteria are in the independent report and runbook. [Reviewed Windows evaluation guide](llm-os/evals/README.md)

**Phase 4 checkpoint.** The bounded executor, paired read-only tool path and offline fixtures are ready for the authorized Phase 5 work. P04.03 remains a mandatory release qualification at Phase 10. [Exact-build live results](LIVE_MODEL_EVALUATION.md#phase-4-checkpoint-qualification) · [Phase 5 proposal](PHASE5_IMPLEMENTATION_PROPOSAL.md)

## Final Phase 4 application corrections

The 4.2 scope check prevented shared negation from granting a read. The final parser keeps that boundary. It resolves source questions in positive instructions and carries a discovery target into a following request for its content or summary. Directory arguments come from path positions such as “under …” and explicit list operands. Output nouns such as “inventory” stay out of the target set. A combined batch still passes validation as a whole before dispatch. Named reads stay bound to the user’s source. An unnamed read after discovery requires an unambiguous match to the user’s description or their explicit request for the sole file. A listing by itself grants no general read authority.

The run-local record keeps three different facts: a name in the request, a name in a successful listing and a successful read with its exact path. Only read observations can supply attributed content. Full inventories are rendered from directory evidence. If generated prose cites an unread file, uses a reference that cannot be validated, or mixes multiple read sources, the renderer can replace it with bounded, labelled excerpts from actual reads. Without a usable read it states the limitation. This handles the earlier unread-source and switched-source cases without another model call. It does not establish that every free-form paraphrase, inference about authorship or conclusion about conflicting dates is true. A long excerpt can omit information and is labelled accordingly.

The checkpoint adds regression tests with different filenames covering positive and negated instructions, indirect references, nested and quoted directories, combined batches, ambiguous discovery, an invented citation and crossed source attribution. Original v1 and v2 thresholds, prompts and labels are unchanged. V1 scored **60/60**, independent v2 **38/38 discovery and 24/24 confirmation** (previously 36/38 and 18/24). Final v4.2 routing scored **14/14 and 16/16**. These are backend and routing measurements. The separate live comparison evaluates real answers. [New regressions](llm-os/tests/test_phase4_checkpoint.py) · [Checkpoint evaluation data](llm-os/evals/reports/checkpoint)

**Final verification.** Full backend 360 passed, one optional Matrix skip. The targeted subsets passed 54/54 permissions, 55/55 reliability and 100/100 provider, execution and tool contract tests. All nine disposable browser/protocol checks passed. Both production builds passed with Node 24.24.0. The offline wheel installed and performed an authenticated synthetic read. The local MCP child passed and 95 installed packages passed dependency checks. Changed Python and critical-rule Ruff checks passed. Backend-wide Ruff retained 25 existing findings. Git whitespace was checked against the complete staged change from Phase 3.

**Phase 5 engineering boundary.** Stable conversation and run identity, transactional persistence, scoped retrieval and source-version validation can be developed using synthetic fixtures. No Phase 4 application defect observed in these regression checks blocks that work. Uncertain model answers must retain their evidence class when stored. Document memory must be scoped independently of natural-language routing. [Design and acceptance criteria](PHASE5_IMPLEMENTATION_PROPOSAL.md)

The offline reference checkpoint is `54d57f1a5272fda400c65c6000ea9307a8012e00`. The offline experiment measures the application with a scripted provider, actual workspace tools and synthetic files. It supplies evidence about execution, routing and failure handling. The separate headless pilot now reports model answers, inference resource use and actual token counts.

## Phase 4.2 engineering and failure analysis

Before editing the runtime, this cycle froze 13 synthetic documents, 14 development prompts, 16 reserved confirmation prompts and a semantic rubric. The release pilot and three repetitions of the twelve previously examined cases are regression measures. The new corpus covers source scope, ambiguity, negative instructions, examples, summaries, completeness, conflicting dates and unsupported role assignments. The harness checks SHA-256, uses only the prompt in each paired request and records raw answers, schemas, model proposals and actual registry calls separately. The person constructing the corpus also assessed the results. The confirmation set is a reserved split, not an external blind review. [Frozen corpus, rubric and manifest](llm-os/evals/v42)

### What the Phase 4.1 traces establish

Each row below identifies the failed attempt(s), the proposed and executed operations, the answer and the resulting engineering decision. Repeated rows have the same behavior with different call IDs. [Original assessment and individual trace files](llm-os/evals/reports/phase41)

| Attempts and requested outcome | Initial offer → model selection → execution and evidence | Actual answer or terminal result | Root cause and correction |
|---|---|---|---|
| Before E2, return all names and the marker | List + read → list → listed three names, no file contents | Asked the user to identify the workspace item | Planning and completion tracking. Keep distinct list/read requirements and allow one repair for a named source. |
| Intermediate pilot v1-36, inventory and open brief | List + read → both → five names and the amber observation | Correct names and color, then disclaimed knowing the source | Observation presentation and final generation. Preserve the call-ID source index with verified paths for synthesis. |
| Second intermediate pilot v1-36, same request | Both → both with invented parent → first list failed, read never ran | Typed tool failure, empty answer | Tool arguments and planning. Validate the entire batch against the requested targets before dispatch. |
| Regressions 1, 2 and 3 v1-30, open named brief for its color | Read → none → none | Asked the user to identify a file already named | Selection and completion. A single skipped, explicit read can be scheduled in the ordinary executor. |
| Regressions 1, 2 and 3 v1-38, locate and report contents | Both → read only → amber observed, discovery outstanding even after a second list offer | Partial result identifying the missing list | Planning. For a verified file and an explicit locate request, permit a bounded listing of its parent and use the observed entry to identify its location. |
| E4, identify crane test owner | Read → read → Friday and “Its owner is unrecorded” | Asserted ownership by “unrecorded individuals” | Final generation and semantic validation. On a role question, distinguish authorship, assignment and missing evidence during synthesis. Score abstention independently. |
| H2, list names and give the marker | Read alone → read invented path → failed, neither observation obtained | Typed tool failure | Mixed-language discovery and argument scope. Recognize short discovery constructions, reject an unrelated path before dispatch. |
| H3, is the owner recorded? | Read → none → none | Asked for the file already specified | Model selection. Apply the same bounded source repair to an unambiguous mixed-language request. |

### Final regression verification

| Independent check on the corrected build | Result |
|---|---|
| Full backend including provider, tool and permission paths | 341 passed, one optional Matrix dependency skip. Phase 4.1 had 323 passes. |
| Targeted permissions / agent reliability | 54/54 permissions, 36/36 reliability across Phase 4.1 and 4.2 |
| Focused provider, execution, tool validation and Phase 2 contracts | 100/100 |
| Frozen original offline | 60/60 outcomes, 34/34 offered-tool precision and recall |
| Independent v2 discovery / confirmation | 36/38 and 18/24, previously 37/38 and 21/24. Misses D15, D29, H07, H09, H10, H15, H21 and H24. Indirect source questions, cues across sentences, spelling variants and Hinglish discovery remain weak. |
| New frozen final routing | 13/14 development and 14/16 confirmation. These counts assess offered schemas only. |
| Browser and protocol | 9/9 disposable local checks |
| Builds and packaging | Frontend Vite/TypeScript and bridge TypeScript passed on Node 24.24.0. Offline wheel install, authenticated synthetic read and MCP child passed. Dependency check passed for 95 packages. |
| Static and whitespace checks | Changed Python files clean. Backend-wide Ruff reported the same 25 findings as Phase 4.1. Git whitespace checks passed for the tracked diff and 73 untracked text files, including the frozen manifest and reports. |

The original frozen inputs and legacy reports were retained. The candidate initially failed five offline backend checks during development. Compatibility fixes restored the extensionless “read brief” route, corrected compound root-list scope and preserved the typed tool failure for a named-source mismatch. The named-source abstention test now checks the newly authorized single attempt on a missing file as well as the original abstention for an unspecified note. The pre-live run then passed 336 tests with one optional skip. After detecting shared negation and filename preferences independently of the live labels, a final scope guard received its own 341-test run. The old independent routing regression and the limits of the targeted live recheck remain part of the result. [Frozen independent inputs](llm-os/evals/v2) · [Final routing output](llm-os/evals/reports/phase42/final_routing.json)

### Responsibility and trade-offs

The router selects registered, permitted schemas from positive instructions. A filename alone supplies no read instruction. The run retains named paths, observed contents, directory entries, outstanding tool types, provenance and one repair flag. An explicitly requested read has no directory prerequisite. A comparison needs both source observations. Summary quality and factual interpretation remain model judgments. Exact inventory and an observed file location can be rendered directly. A missing document, an unexpected target, exhausted resources or cancellation ends the relevant operation through the existing typed path.

A scheduled call has its own call ID, passes the same batch preflight, quota, timeout, cancellation and registry permissions, and is counted separately from proposals received from the provider. Its observation is sent back to the model before final synthesis. Named-path checks reject guessed files as a batch. Role-sensitive synthesis asks for direct attribution and explicit uncertainty. It is a prompt-level aid, not a semantic proof. Narrow lexical recognition is inexpensive on this laptop and still has coverage limits, especially with indirect requests or mixed-language references. A process-level RAM measurement includes the Ollama server and runner but excludes Windows and the application test process.

**Interview learning.** Explain a failed run by following one requested fact from the user prompt through schema offer, proposed argument, permitted dispatch, observation and final claim. A missing read and a false owner after a successful read need different corrections. Count application repairs separately to make the model’s own reliability visible. [Measured outcomes and release decision](LIVE_MODEL_EVALUATION.md#phase-42-live-qualification)

## Phase 4.1 reliability engineering

**Root cause before changes.** The frozen summary used the correct read schema and returned 16 structurally valid proposals in two replies. Three calls with fresh IDs read the same file. The second reply consumed its 256-token output allowance and ended with `output_limit`. The loop's ID check prevented protocol replay, but it offered the same read tool again after the needed evidence was available. The model supplied the repetition and the application allowed it to persist. In the combined task, one list and two reads succeeded. The returned answer quoted the correct file and omitted the inventory. The runtime checked which tool names had run without checking which user-visible results were delivered.

The original 143-character system message asked for relative paths, untrusted observations, grounded claims, citations and clarification. Both tools required one string path. Both had generic descriptions. The historical collector retained aggregate proposal validity, dispatch paths and the final text, including the empty summary. It did not retain every wire ID, undelivered argument, or intermediate reply. The reviewed source shows how the assistant call and its tool-role observation were linked by ID and how the fitter retained the current turn. Neither failure reported context overflow, timeout, invalid JSON, permission denial or a missing tool. The 8,192-token context and original output cap were retained. [Original responses and traces](llm-os/evals/reports/qwen25-3b-2026-12-26-pilot.json)

**Execution changes.** The router still controls the initial schema offer. A temporary evidence object records the requested tool types, explicit source paths, completed operations and complete authorized listings. The runtime can narrow a later offer to outstanding operations. Once identifiable evidence is collected, the next ordinary model call receives no tool schemas and asks for the final answer. Multiple observations carry one source index in the last tool-role message, budgeted before inference and keyed by the original call IDs. A repeated proposal on an answer-only round cannot dispatch. Typed provider failures, deadlines and cancellation retain their ordinary paths.

A successful read can leave a version receipt inside that execution. Every equivalent proposal still passes batch validation, registry authorization, workspace pinning, an actual read-access open, link checks and handle identity checks. The receipt is keyed by the boundary and validated path, with device, file ID, size, mtime and change time. Windows obtains change time from the open handle. An active writer that prevents a share-read-only open forces an ordinary uncached read. Only complete small observations qualify. An unchanged receipt produces a short tool-role reference under the new call ID. Changed files are read again. Listings, connectors and side effects are outside the file reuse mechanism.

For an explicit full inventory, an omitted entry can be supplied from the bounded listing itself. For multi-source reads, the runtime checks the named sources and can request one bounded repair for missing evidence or attribution. After an unsuccessful repair it returns a partial result. These checks verify source coverage. Meaning, accuracy and arbitrary subquestions still require evaluation. There is no durable task state. The existing byte-based context budget also applies to the extra source references. [Execution loop](llm-os/nanobot/agent/inference.py) · [Evidence handling](llm-os/nanobot/agent/evidence.py)

**Evaluation design.** Independent names, source facts, case expectations and fault cases were written before changing production code. Two English cases were measured on the original backend and used for a paired parameter comparison on the revised backend. Additional English and exploratory Hinglish cases use separate denominators. The six original pilot inputs, semantic scoring rubric and repeated-trial thresholds are unchanged. [Prespecified cases](llm-os/evals/reliability_cases.json) · [Phase 4.1 live results](LIVE_MODEL_EVALUATION.md#phase-41-live-qualification)

| Interview question | Engineering answer |
|---|---|
| Why is a unique tool-call ID insufficient? | IDs correlate protocol messages. Different IDs can still request identical work against the same resource version. |
| How can an unchanged file be reused after permissions change? | The new proposal must pass current authorization and open the file for read access. A failure or uncertain version prevents reuse. |
| When does the model stop seeing tools? | On the synthesis round after the required evidence is collected. Missing evidence can use a bounded repair inside the original call, token and time limits. |
| Why can a passing HTTP response still fail qualification? | The combined response must communicate both the requested inventory and grounded file result. Code 200 confirms transport; the rubric scores the user-visible answer. |
| What remains a model judgment? | A structurally complete answer may still misinterpret a document or make an unsupported claim. Live semantic review and the repeated qualification gates test that risk. |

## How a turn works

### Phase 3 checkpoint

```mermaid
sequenceDiagram
    actor User
    participant API as Paired HTTP or CLI
    participant Agent as AgentLoop
    participant Model as Provider
    participant Registry as Authorized tools
    User->>API: Prompt
    API->>Agent: Correlated message and pinned workspace
    Agent->>Agent: System, history, runtime metadata and user
    loop Up to iteration limit
        Agent->>Model: Messages and all registered schemas
        alt Tool call
            Model-->>Agent: ID, name and arguments
            Agent->>Registry: Execute under policy
            Registry-->>Agent: Observation or failure
            Agent->>Agent: Append assistant call and tool message
        else Final content or legacy failure
            Model-->>Agent: Text and finish reason
        end
    end
    Agent-->>API: Reply or coarse failure
    API-->>User: Text or HTTP error
```

The production runtime built a scratch session separately from the selected document root. Ordinary inference used a fixed loopback endpoint. User turns could read and list the selected workspace. The separately approved status connector could add a third tool. HTTP history was transient. CLI history and memory consolidation used the runtime workspace. The read-only context builder already excluded personal bootstrap files and durable memory from its system prompt.

The default agent sent both workspace schemas for every request. The optional `ToolRouter` selected the first matching external domain and then included every native tool. Its append guard checked a different heading from the one it generated. That was a potential duplication bug. The active Phase 3 baseline recorded **zero** duplicate blocks because composition did not attach that router. Each request still carried clock, channel and correlation metadata in the user message.

Phase 3 already rejected known error finishes and denied tools. Empty completions, output exhaustion and certain partial streams could look successful. The custom adapter repaired malformed JSON, LiteLLM assigned new call IDs, and some adapter errors included upstream text. The child loop had independent timeout and termination behavior. There was no shared task token ledger or labeled comparison set.

### Phase 4 working tree

```mermaid
sequenceDiagram
    actor User
    participant Entry as HTTP or CLI
    participant Turn as Bounded turn
    participant Router as Rules and policy
    participant Model as Provider adapter
    participant Tools as Workspace registry
    User->>Entry: Prompt
    Entry->>Turn: Authorized request with correlation
    Turn->>Router: Current user text and live registry
    Router-->>Turn: Union of permitted matching schemas
    loop Within deadline and task budget
        Turn->>Turn: Fit complete history turns and reserve output
        Turn->>Model: Typed request, selected schemas, token ceiling
        alt Eligible transient error
            Model-->>Turn: Safe failure and retry guidance
            Turn->>Turn: Charge attempt and wait if budget permits
        else Tool proposals
            Model-->>Turn: Original IDs and parsed arguments
            Turn->>Turn: Validate whole batch before dispatch
            Turn->>Tools: Authorize each invocation again
            Tools-->>Turn: Bounded observation linked to call ID
        else Final answer or terminal failure
            Model-->>Turn: Checked result
        end
    end
    Turn-->>Entry: Answer or failure code and task usage
    Entry-->>User: Final response or error state
```

The parent and child now share one executor. The existing router reads the entire current prompt, including multiple paragraphs. Independent lexical rules match file reading, directory discovery and connector status. The result is the intersection with registered tools and currently allowed capabilities. No inference is spent on schema selection. Ambiguous text can receive an ordinary clarification. If a routed workspace operation lacks an observation, the executor returns an evidence request. Observations are untrusted `tool` messages. Their call IDs point back to the exact name and requested relative path. A failed or denied tool ends that turn before another model completion can claim success. Correct interpretation of a real observation still depends on the model.

## Provider contract and execution controls

`ModelRequest` carries messages, selected schemas, model, temperature, output maximum and optional reasoning effort. A provider implements the existing `chat` and `get_default_model` interface. The application boundary attaches adapter/model identity and validates the returned content, finish reason, calls and optional usage. An empty usage mapping means usage was unreported. An explicit numeric zero remains meaningful. Raw provider exception text, document text, arguments and reasoning are excluded from public errors and usage headers.

The custom OpenAI-compatible adapter disables SDK retries. LiteLLM receives `num_retries=0`, preserves source IDs and decodes arguments strictly. The Codex adapter collects SSE events internally and requires a terminal provider event before releasing the result. Its OAuth, real service behavior and model-specific parameters remain live-unverified. Frontend chat uses a final HTTP response. Browser progress notifications carry local progress text rather than token streaming. Adapter catalog entries describe potential compatibility. Runtime composition continues to admit the fixed local endpoint for ordinary inference. Cloud document approval still binds the original OpenAI destination and `gpt-4o-mini`.

| Public error code | HTTP | Handling |
|---|---:|---|
| `invalid_request`, `unsupported` | 422 | Change input or model configuration |
| `permission_denied` | 403 | End the turn and record denial |
| `configuration`, `authentication` | 503 | Owner checks provider settings or credentials |
| `context_limit` | 413 | Reduce the essential request or adjust the configured context |
| `output_limit`, `budget_exhausted` | 422 | Output, iteration, model, tool or task ceiling reached |
| `rate_limit`, `quota` | 429 | Only a temporary rate limit is eligible for retry |
| `unavailable` | 503 | Retry only a classified temporary transport or server failure |
| `timeout` | 504 | A read-only inference attempt may retry within the deadline |
| `cancelled` | 499 | Finish or propagate cancellation |
| `uncertain` | 504 | A waiter expired or an operation's outcome is unknown. Check state before another attempt |
| `malformed_arguments`, `tool_failed`, `refusal` | 422 | End the turn, subject to the narrow missing-field correction below |
| `empty_response`, `invalid_response` | 502 | Invalid upstream completion |
| `archive_failed` | 503 | Keep the existing session for recovery |

HTTP preserves the existing successful response body and string error detail. `X-Agent-Error` distinguishes inference failures. `X-Agent-Usage` carries numeric turn measurements and the input count method when available. A frontend transport interruption can occur after work starts. The CLI's direct path raises a typed error and interactive mode displays failures separately. The already-approved cloud transfer has its own transport, uncertainty status and single-use receipt.

| Setting in `agents.defaults.execution` | Default | Enforced ceiling |
|---|---:|---:|
| `requestSeconds`, `taskSeconds` | 30, 120 | 120, 600 seconds |
| `modelCalls`, `toolCalls` | 12, 12 | 64 each |
| `retries` | 1 per task | 3 |
| `contextTokens`, `outputTokens` | 32,768, 4,096 | 1,048,576 and 32,768 |
| `observationChars` | 4,096 | 65,536 |
| `taskTokens` | 131,072 | 4,194,304 |

The effective output limit also honors the existing `maxTokens`. The parent's `maxToolIterations` and the child’s 15-iteration cap are further bounded by total model calls. An owner can save and reload a validated partial execution settings patch in the configured profile. The local read-only HTTP profile uses built-in defaults. A task charges estimated input plus reserved output on every attempt, including failed attempts. Separately reported actual usage is accumulated where the provider supplies it. A returned completion that exceeds the output ceiling ends the turn. When completion usage is absent, a conservative UTF-8 payload estimate bounds generated text, reasoning and tool arguments. This may reject some responses that a model-specific tokenizer would admit. Model-reported overages can only be detected after the reply.

Retries use exponential backoff with jitter starting at 50–100 ms. The greater of the local delay and provider retry guidance must fit the deadline. The application recognizes HTTP-date, seconds, millisecond guidance and a provider directive to stop. A retry resends the inference request with its existing observations. It does not re-execute the tools that produced them. The executor has no retry path for sensitive actions or uncertain effects.

A malformed ID, duplicate, unavailable tool, wrong value type or extra argument terminates a batch before the first executor runs. The registry remains authoritative at execution. One narrow correction is available when a single permitted call has an ID and omits all required arguments before any tool has run. The model receives a linked validation message, consumes another model attempt, and must supply a fresh ID. A second error terminates the turn.

## Context, measurement and algorithm cost

The request begins with one trusted system message. The latest user text is kept verbatim. Earlier whole user turns are discarded oldest first to make room for selected schemas and reserved output. Current tool calls and results remain linked. The executor marks clipped observations explicitly. Essential messages that exceed the window cause a typed rejection before the provider call.

Unknown local tokenizers use the UTF-8 size of compact serialized messages and schemas plus framing allowance as a conservative **estimate**. A model-specific local counting hook can supply a tokenizer estimate. The LiteLLM adapter uses its bundled vocabulary for its known DeepSeek chat/reasoner mappings. Tokenizing serialized application messages still estimates provider framing. Local model capacity is owner-configured unless catalog metadata supplies a smaller ceiling. Only provider usage fields count toward reported input/output/total tokens. This design avoids a vocabulary download during request preparation.

| Algorithm | Time | Extra space |
|---|---|---|
| Lexical routing | Linear scan of prompt per fixed rule | Selected schemas |
| Context fitting | Up to O(turns × serialized window size) when many old turns are discarded | O(window size) |
| Batch preflight | Linear in call count and argument/schema size for current flat schemas | O(distinct call IDs) |
| Iteration and retry accounting | O(1) per attempt apart from request serialization | O(1) counters per task |
| Evaluation | Sum of actual fixture turn costs, then O(cases log cases) for latency sorting | O(cases plus per-task observations) |

## Original offline experiment

Dataset v1 contains 24 development and 36 held-out prompts. The split and expected outcomes were written before the application changes. This is an authored holdout. An independent prompt collection would improve external validity. Cases share a disposable workspace containing current/older briefs, an agenda, a document with missing information and a long document. Every case specifies an ID, split, input, recipe, expected schema set, denial expectation and either required answer text or an error class. Error recipes inject synthetic transport or malformed model outcomes. Both versions receive the same scripted proposals. The executor decides whether they run. Filesystem and connector permission tests also exercise the real authorization boundary.

The runner posts through paired ASGI HTTP, measures time until the terminal response and records schema offers, calls, successful executions, safe errors and prompt sizes. It also runs the standalone router separately, outside the timer. Selection uses the first offer per request. Precision is relevant offers / all offers. Recall is relevant offers / all required tools. Micro F1 is 2TP / (2TP + FP + FN). A no-tool case contributes false positives for extra schemas and has its own exact-match score. A request stopped before model submission has no observed offer. A separately measured standalone selection is available for every prompt.

Success means the expected terminal code on a failure case, or a successful HTTP response containing the predefined reference text. Grounding and abstention are scored on their relevant subsets. For scripted responses this checks evidence transport and control flow. A valid proposed tool call has a known tool, a fresh ID within its response and matching argument fields and types. An entire batch can still be rejected. Successful executions / proposals can therefore fall as invalid batches are rejected earlier. Counts of actual executions are reported separately. The baseline already returned appropriate HTTP statuses in some cases. Its 0/28 error-code score measures the absence of the new public classification.

| Measurement | Phase 3 | Phase 4 |
|---|---:|---:|
| Expected task outcome, all / held-out | 30/60 · 19/36 | 60/60 · 36/36 |
| Held-out precision · recall · F1 | 20/72 · 20/20 · 40/92 | 20/21 · 20/20 · 40/41 |
| Irrelevant schemas · missed required schemas | 86 · 0 | 1 · 0 |
| Full mixed-intent coverage | 6/6 | 6/6 |
| Exact no-tool selection on observed offers | 0/32 | 29/30 |
| Correct error class · permission denial | 0/28 · 4/4 | 28/28 · 4/4 |
| Grounded answer · correct abstention | 19/19 · 5/5 | 19/19 · 5/5 |
| Valid proposals · successful executions | 31/40 · 32/40 | 31/40 · 28/40 |
| Model calls · tool dispatches per 60 tasks | 90 · 40 | 91 · 30 |
| Retried tasks | 0/60 | 6/60 |
| Mean system / schema / message-context characters per call | 153 / 480 / 2,459.66 | 143 / 198.96 / 382.03 |
| Duplicate active-tool instruction blocks | 0 | 0 |
| Application latency p50 / p95, 60 tasks | 0.90 / 3.47 ms | 1.37 / 77.39 ms |
| Calls reporting actual tokens | 0/90 | 0/91 |

Two oversized inputs stopped before submission. Six tasks used a retry, including two successful recoveries. Retry waits increased tail latency. These timings include local execution and scheduling on this machine. The large fall in average context size includes rejecting oversized requests and bounding observations. Mean schema size fell by about 59%. As a rough character-count proxy only, 480 and 199 characters at four characters per token translate to about 120 and 50 token equivalents per call. The fixture supplies neither a tokenizer nor usage counts. Actual token savings and pricing are unmeasured. The remaining false positive was “Summarize this sentence.” The lexical rule treated it as a document request.

The first baseline measurement ran against the clean Phase 3 source before implementation. The published baseline replay used an archive of the same commit to include the standalone router comparison. Timings naturally vary. The JSON contains per-case outcomes, expected labels and measurements. [Phase 3 report](llm-os/evals/reports/baseline.md) · [Phase 4 report](llm-os/evals/reports/phase4.md) · [Baseline JSON](llm-os/evals/reports/baseline.json) · [Phase 4 JSON](llm-os/evals/reports/phase4.json)

## Original regression results on Windows

| Check | Observed result |
|---|---|
| Complete backend | 270 passed in 11.05 s, zero failures, one optional Matrix skip. The Phase 3 baseline was 217 passes with the same skip. |
| Phase 3 permissions subset | 54/54 passed, including authentication, credential protection, approval binding and single-use confirmation |
| Desktop, proxy and loopback | 8/8 passed. The seven baseline checks and a new Terminal error-state check ran against the production bundle. |
| Frontend and bridge | Vite/TypeScript production build passed. Bridge TypeScript production build passed. |
| Optional MCP | 1/1 passed with the real local stdio child, disconnect and teardown |
| Installed wheel | Offline build, installation, isolated import, application startup, authenticated pairing and synthetic file read passed |
| Static analysis | 25 backend-wide Ruff findings, down from the baseline of 34. The remaining findings are in existing channel and test modules. |
| Git whitespace | Tracked changes and new source/report files checked. |

The fixture, tokenizer and protocol tests ran with external DNS and network access disabled. The package smoke reused the installed core dependency libraries. The optional Matrix module remains skipped because its extra is absent. The remaining live verification concerns real model responses, usage, resource requirements and variance.

## Windows reproduction

From the repository root, use the installed backend environment and frontend dependencies. Output under the temporary directory keeps local replay reports separate from the checked-in reference files.

```powershell
Set-Location llm-os
$python = (Resolve-Path .venv/Scripts/python.exe).Path
& $python -I -X utf8 evals/runner.py --output "$env:TEMP/phase4-replay.json"
& $python -I -X utf8 tests/smoke/verify_phase3.py core
& $python -I -X utf8 tests/smoke/verify_phase3.py permissions
& $python -I -X utf8 tests/smoke/verify_phase4_install.py wheel
& $python -I -X utf8 tests/smoke/verify_phase4_install.py mcp
.\.venv\Scripts\ruff.exe check --no-cache --statistics .
Push-Location bridge
npm.cmd run build
Pop-Location
Push-Location ../os_frontend
npm.cmd run build
Pop-Location
& $python -I -X utf8 tests/smoke/verify_phase3.py browser
git diff --check
```

The wheel check installs the built package into a fresh environment, reuses locked dependency libraries, verifies the import location, starts the service, pairs and reads a synthetic file. The MCP command requires its optional extra in the local uv cache. The browser smoke requires installed Chrome and a Node version supported by the frontend.

To replay the baseline from the repository root, use a new temporary extraction directory. Git history and the working tree are untouched.

```powershell
$baselineDir = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $baselineDir | Out-Null
git archive --format=zip -o "$baselineDir/source.zip" 54d57f1 llm-os
Expand-Archive -LiteralPath "$baselineDir/source.zip" -DestinationPath $baselineDir
.\llm-os\.venv\Scripts\python.exe -I -X utf8 llm-os/evals/runner.py --source "$baselineDir/llm-os" --output "$baselineDir/baseline.json"
```

## Opt-in live qualification

**Local pilot and repeated trials executed.** The original CPU baseline used 2,474 input and 781 output tokens for 4/6 behaviors. Phase 4.1 used 1,592 input and 240 output tokens for a 6/6 pilot. All three required held-out runs completed and each scored 10/12. [Phase 4.1 per-case review](LIVE_MODEL_EVALUATION.md#phase-41-live-qualification) · [Acceptance criteria](llm-os/evals/README.md)

## Review map and rollback

| Area | Files |
|---|---|
| Request, result, capabilities, error taxonomy and adapters | `llm-os/nanobot/providers/{base,errors,custom_provider,litellm_provider,openai_codex_provider}.py` |
| Routing, prompt construction, budgets, parent and child execution | `llm-os/nanobot/agent/{tool_router,context,inference,loop,subagent}.py` |
| Tool types, history boundaries, auxiliary inference | `llm-os/nanobot/agent/tools/base.py`, `agent/memory.py`, `session/manager.py`, `heartbeat/service.py` under `llm-os/nanobot` |
| Configuration, reload, bus errors, usage, CLI | `llm-os/nanobot/config/schema.py`, `runtime.py`, `api/{admin,application,execution}.py`, `cli/commands.py` under `llm-os/nanobot` |
| Terminal failure rendering | `os_frontend/src/components/apps/Terminal.tsx` |
| Regression coverage | `llm-os/tests/{test_phase4_inference,test_phase2_review,test_phase3_review,test_local_startup}.py`, `tests/smoke/{phase2,verify_phase4_install}.py` |
| Evaluation and planning | `llm-os/evals/{cases_v1,runner}.py`, `llm-os/evals/reports/{baseline,phase4}.{md,json}`, `AI_EVALUATION.md`, `PROJECT_MASTER_PLAN.md` |

The existing provider registry and cloud approval binding required no dependency or destination change. Model-specific structured response capability can be unknown. Live structured output conformance, real Codex/LiteLLM service compatibility, calibrated token estimates for the local model, semantic retrieval, durable execution receipts and persistent conversation memory remain outside the demonstrated results. A selected schema cannot establish that a model used the right file, understood the document, or gave a complete citation. Those are live evaluation questions.

For a reversible comparison, run `git worktree add --detach ../phase3-reference 54d57f1` from the repository root, then run the baseline with `--source ../phase3-reference/llm-os`. This preserves current work. To roll back a future accepted Phase 4 checkpoint, use `git revert <phase-4-commit>` and rerun the Phase 3 smoke commands. The current working tree is uncommitted. Suggested commit message for later review: `feat: bound model execution and evaluate policy-aware tool routing`.

## Interview questions

| Question | Answer using this implementation |
|---|---|
| What makes this an agent loop? | A model can propose a read, receive the observation, and use a second completion to answer. Every round spends from the same task budget. |
| What is function calling? | The model emits a tool name, call ID and argument object. Application code decides whether to execute it and links the result back to that ID. |
| What makes output structured? | A schema defines required fields and their types. The app validates the proposed object before execution. A well-formed object can still request a prohibited action. |
| Why route tools? | A greeting needs no filesystem schema. A request to list a folder and read a brief needs both. Independent lexical rules offer the union with no extra model call. |
| What is a context window? | It is the model's combined input/output capacity. Tool schemas and prior observations consume it alongside the user prompt. |
| Why distinguish token counts? | A tokenizer splits text according to a vocabulary. A byte or character estimate can budget an unknown model. Only provider-reported usage describes the provider's accounting. |
| What did prompt engineering change? | One short system instruction identifies observations as data. The user message keeps its original text and tool results occupy their own roles. |
| How do you trim history safely? | Drop an old turn as a unit. Keep system instructions, the current request and its call/result pairs, or reject the oversized input. |
| How do you handle hallucination? | Require observations for routed evidence requests, surface tool failures and ask for missing evidence. Compare actual answers with known synthetic document contents. |
| Why backoff and jitter? | A temporary rate limit may clear. Increasing delays and random spacing reduce synchronized retries. A task-wide retry/time budget prevents an unbounded wait. |
| How do you add a provider? | Implement the existing chat abstraction and map identity, finish, usage, calls and safe errors. Catalog capability claims and offline protocol fixtures are separate from live qualification. |
| How do precision and recall differ? | Held-out selection offered 21 tools. Twenty were useful, giving 20/21 precision. All 20 required tools were offered, giving 20/20 recall. F1 combines both. |
| What do offline and live evaluation measure? | Scripted faults can prove that a retry preserves a read observation. A live model must demonstrate that it actually chooses a useful read and interprets its result. |
| Why report p50 and p95? | Half of tasks finish at or below the median. The 95th percentile makes retry waits visible even when most turns complete quickly. |
| How do accuracy, latency and cost interact? | Fewer schemas reduced serialized input. A retry recovered two scripted tasks and increased tail latency. Model quality and monetary savings still require measured live usage. |

The SDK documents its built-in retry behavior and the function-calling guide describes the application's tool-execution step. LiteLLM documents exception mapping and completion retry options. Local protocol tests exercise the installed OpenAI 2.54.0, LiteLLM 1.115.1 and httpx 0.29.0 versions. [OpenAI Python retries](https://github.com/openai/openai-python#retries) · [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling) · [LiteLLM exceptions](https://docs.litellm.ai/docs/exception_mapping) · [LiteLLM retries](https://docs.litellm.ai/docs/completion/reliable_completions)
