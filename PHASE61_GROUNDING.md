# Phase 6.1 document grounding qualification

**Historical Phase 6.1 decision.** Phase 6 was blocked at this measurement. The tables and failed cases below retain the original evidence. The final correction and fresh qualification supersede this disposition. [Final Phase 6 acceptance](PHASE6_ACCEPTANCE.md)

The unchanged 60-question scorer improved from **46/60 to 57/60**. All five original conflict answers now present both values with their sources. The fresh 44-question confirmation set scored **40/44**. It exposed a contradictory partial answer to an ownership question and a missed completion-status disagreement despite both sources reaching the selector. These are application defects within the intended document workflow. Phase 7 remains on hold. P04.03 retains its original thresholds as a mandatory Phase 10 release requirement.

## Baseline and denominators

The original runner reproduced the previous result file byte-for-byte before production changes. Its six mutually exclusive question groups were 20 direct, 15 missing, 10 partial, 5 conflicting, 5 multi-document and 5 exploratory. Four exploratory questions had evidence and one was intentionally ambiguous. Consequently 44 questions had at least one expected source, and 16 permitted an answer without a citation. The 44 include partial questions for which a complete response must identify the unsupported part. There were 54 expected question/document associations, since a question can need several sources. [Historical results](llm-os/evals/p6_review/after.json) · [Instrumented reproduction](llm-os/evals/p61/baseline.json)

Of 14 incorrect outcomes, 13 were false abstentions and one was an ambiguous question answered with unrelated evidence. All five incomplete conflict cases were also false abstentions. Their retrieval missed one side and the filter rejected the other. Counting those three descriptions as independent failures would inflate the total. The baseline’s ten correctly qualified partial responses were also inspected. The analysis table gives every unsuccessful case and every partial case, including actual passage text, answer, available evidence, expected values and correction. [Case-by-case failure analysis](llm-os/evals/p61/baseline-analysis.md)

| Observed failure | Cases | What the trace established |
|---|---:|---|
| Entire required source absent from top three | 6 | Five location queries and one multilingual location query ranked other documents about the same inspection above the schedule. The old location filter ran only after the cutoff. |
| Missing one side of a conflict and rejecting the other | 5 | Draft calendars reached the provider. Whole-question majority overlap discarded their quotations. Current schedules never reached the provider. There was no fact-level comparison of the proposed values. |
| Right passage retrieved and rejected | 2 | The exploratory day and leadership questions retrieved the correct source. The post-selection lexical gate rejected it. |
| Three valid but irrelevant citations | 1 | R60 asked “which one?” without specifying an attribute. The contact, ledger and calendar all resolved, but none established the intended question. |
| Missing part unnamed | 10 labelled partial successes | The old qualifier indicated partial support without identifying the unsupported request. |

All retrieved passages reached the eager selector on every baseline case. The fixture suggested them all. The recorded failures did not arise from production context truncation or from the fixture ignoring a candidate. This fixture cannot evaluate a real model’s ability to select quotations, understand language or generate a faithful paraphrase.

## One correction cycle

The evaluation-only confirmation file was frozen before the implementation changed. It contains 44 labelled questions and 15 synthetic documents, including similar filenames, distractors, statement dates, explicit and missing ownership, scoped drafts, Hinglish, multi-part requests and disagreements. Each expected value is bound to its source. Missing facets and allowed answer states are recorded. The frozen SHA-256 was `be9d0944cbe8038d79b3df386976bb02631efdc06dbd0d85e7d63244165268612`. Development used a separate small set of hand-written relation, scope, negation-boundary and receipt cases. The confirmation run took place once after the implementation stabilized. Dataset construction and implementation took place in the same review session. The separation is by artifacts and execution order, without a claim of independent human blinding. [Confirmation labels](llm-os/evals/p61/confirmation.json) · [Development tests](llm-os/tests/test_phase61_grounding.py)

1. The saved turn builds its normal authorized conversation context. For a grounded search, the query interpreter identifies requested attributes, subject words and explicit scope words. Conjunctions can produce separate requests, and simple named comparisons retain separate subject groups.
2. SQLite FTS5 retrieves a bounded passage shortlist ordered by BM25. The grounded path reranks passages by witnessed requested attributes, lexical coverage and the existing lexical score before taking at most three current passages. Ordinary document search retains its historical ranking. Retrieved bytes are revalidated through the workspace boundary. Separate spans from the same version can now survive selection.
3. The existing bounded model decision proposes exact quotations. The application checks statement boundaries, requested subject, relation and recognizable value form. It retains the source statement with the claim. Equal quotations are suppressed. Filenames and filesystem modification times provide no factual authority. A missing or rejected quotation cannot add a fact.
4. The assessor groups witnessed values by requested attribute and subject. Differing values from the selected statements are shown with separate source references. It identifies the disputed attribute and leaves authority unresolved. Explicit draft or revised scope can restrict which statement answers a question. A recent edit or a later calendar date alone cannot resolve a disagreement.
5. Missing parts are named alongside supported parts. An unclear choice can request clarification. The terminal response reports `answer_status` independently of run execution status. The backend supplies the classification used by the saved Terminal. A grounded run can complete successfully with insufficient evidence.
6. The existing commit rechecks source bytes and indexed spans. Schema 5 preserves additional passage references for one source under a cascading foreign key. Replay revalidates all spans. The initial source row still supports older records. Removing a referenced span makes the current response and assessment unavailable. No additional model call, permission, service or external dependency was introduced. [Database contract](DATABASE_DESIGN.md) · [Paired API](API_REFERENCE.md)

The supported checks recognize explicit textual relations and common date, money, person, place and status forms. They do not prove general entailment. Conjunct parsing, value normalization, evidence beyond the top three, statements whose subject is implied by a heading, and authority across versions remain limited. An omitted or unrecognized competing source can leave an apparently supported answer. The answer applies to the selected evidence.

## Comparable experiments

All runs used the same Windows runtime, SQLite 3.54.1 with FTS5, synthetic workspace files, K=3 and an eager offline quotation selector. The ablation used the current assessor with the old lexical retrieval path. The production variant added grounded passage selection to that assessor. The historical runner was also executed unchanged against the final implementation.

| Metric | Before | Current assessor, lexical candidates | Full correction | Fresh confirmation |
|---|---:|---:|---:|---:|
| Fully correct, source-bound and classified | 46/60 | 48/60 | 58/60 | 40/44 |
| Fully supported single/multiple-fact answers | 21/29 | 22/29 | 27/29 | 20/23 |
| Missing-information abstention | 15/15 | 15/15 | 15/15 | 7/7 |
| False abstention where evidence existed | 13/44 | 7/44 | 2/44 | 2/34 |
| Response with an out-of-label citation or unsupported uncited answer | 1/60 | 0/60 | 0/60 | 1/44 |
| Complete partial answers | 10/10 | 10/10 | 10/10 | 5/5 |
| Complete conflicting answers | 0/5 | 0/5 | 5/5 | 5/6 |
| Correct clarification of ambiguity | 0/1 | 1/1 | 1/1 | 3/3 |
| Resolvable citations | 39/39 | 42/42 | 52/52 | 40/40 |
| Citations to labelled relevant sources | 36/39 | 42/42 | 52/52 | 39/40 |
| Expected source/value pairs verified in attributed answer blocks | 36/54 | 42/54 | 52/54 | 42/45 |
| Actual grounded retrieval document recall at 3 | 43/54 | 43/54 | 53/54 | 42/42 |
| Actual grounded retrieval passage precision at 3 | 43/180 | 43/180 | 53/180 | 42/123 |

The unchanged scorer gives **57/60** because R60 now asks for clarification and the historical rubric requires an exact canned abstention for a question without labelled evidence. It also queries the ordinary search endpoint separately, yielding 43/54 on that endpoint. The instrumented runner observes the actual grounded provider input and reports the appropriate clarification separately. Both results are preserved. The unchanged scorer gives 20/20 direct, 15/15 missing, 10/10 partial, 5/5 conflict, 5/5 multi-document and 2/5 exploratory. All provisional regression targets were reached using the original labels. [Unchanged scorer output](llm-os/evals/p61/original-scorer.json) · [Ablation](llm-os/evals/p61/lexical-only.json) · [Final regression traces](llm-os/evals/p61/regression.json)

The harness checks unique IDs and full dataset counts. Terminal failures remain failed outcomes. Every returned citation is opened. The cited bytes must match the synthetic document span, and each expected claim value must appear inside its attributed source block. A partial answer on the confirmation set must also name the labelled missing component. A conflict needs the conflicting classification and all expected values and sources. The relevance column counts references to labelled sources. The next column measures source-bound value coverage. Extraneous but true material can fail the exact-source rubric. Neither score is a general factuality oracle. [Evaluation implementation](llm-os/evals/p61/evaluate.py)

| Performance on the same 60 questions | Baseline | Assessor only | Assessor and reranking |
|---|---:|---:|---:|
| Retrieval p50 / p95 ms, 60 calls | 4.649 / 5.376 | 6.777 / 9.662 | 7.686 / 10.471 |
| Saved conversation context p50 / p95 ms, 60 calls | 3.805 / 4.369 | 5.431 / 6.833 | 5.290 / 6.187 |
| Process working set first / peak / last MiB, 61 samples | 63.00 / 68.12 / 68.12 | 62.97 / 68.07 / 68.07 | 63.21 / 67.86 / 67.86 |

The assessor-only experiment tested whether better interpretation and claim validation could overcome missing candidates. It improved fully correct outcomes by two and eliminated unlabelled citations, but recovered no complete conflict. The combined path recovered ten more complete outcomes and ten additional relevant source associations. Keep the assessor and the bounded reranker. The additional measured retrieval p95 versus the ablation was 0.809 ms. The end-to-end baseline comparison includes run-to-run variation, also visible in the unchanged context stage. RSS samples include the Python client, server and SQLite, and omit transient peaks between observations. No filename weighting, larger K, unbounded adjacent expansion or additional retrieval service was adopted.

On the fresh set, 44 retrieval calls had p50/p95 7.282/9.637 ms. The same 44 context calls had p50/p95 5.349/6.733 ms. Process working set was 63.38/68.27/68.27 MiB across 45 samples. Every available candidate reached the fixture. There were 43 provider calls for 44 requests because one question had no candidates. Each frozen regression variant used 60 calls for 60 requests.

## Confirmation findings and readiness

The confirmation category scores were 6/6 direct, 4/6 paraphrase, 6/6 missing, 5/5 partial, 5/6 conflict, 4/5 multi-document, 3/3 ambiguous, 4/4 Hinglish and 3/3 explicitly scoped. One Hinglish question asked for missing ownership, accounting for the seventh insufficient-evidence case. All 42 expected document associations were retrieved. The following misses happened after retrieval. [First confirmation output](llm-os/evals/p61/confirmed.json)

| ID | Observed result | Disposition |
|---|---|---|
| C11 | “In charge of” matched both ownership and the fee term “charge.” The answer cited the correct owner and simultaneously said that the ownership question lacked evidence. | Application defect in overlapping intent recognition. A known supported fact must not acquire a contradictory missing-fact qualification. |
| C12 | The grant deadline was present. Requiring the extra literal subject term “applications” rejected the grant deadline statement. | Paraphrase and subject-normalization limitation. The conservative abstention was factually safe. |
| C27 | Both Sable register statements reached the selector, one complete and the other pending. “Completion” remained a required topic word when interpreting “completion status,” so neither value survived. | Application defect in interpreting the explicit status attribute. Conflict coverage on the fresh set remains incomplete. |
| C34 | Both requested facts were present. An additional revised passage also stated Wind Pier, and mentioned a different weekday. | Exact-source rubric rejects the additional citation. It corroborates the requested location, while the incidental weekday adds unnecessary detail. Keep the original score and labels. |

R24 and R48 remain false abstentions in the original benchmark. The former missed its location passage in a mixed-script query. The latter retrieved the correct passage and failed to map the Spanish leadership phrase. These language limitations are separate from the ordinary ownership and completion-status defects. The application was left at the revision evaluated by the holdout. Closing P06.02 requires general correction of the two confirmed interpretation defects and fresh independent evidence. Live inference remains separately gated.

## Final regression verification

| Verification on the corrected application | Result |
|---|---|
| Full backend suite | 442 passed, one existing optional Matrix skip |
| New Phase 6.1 development, persistence and migration regressions | 13/13 in normal and reversed order |
| Original Phase 6 workflow and independent regression | 21/21 and 12/12, both orders |
| Phase 5 database, memory, retrieval and citation regression | 36/36, both orders |
| Abrupt-process crash and recovery | 5/5 |
| Permission, agent reliability and provider/tool/API contracts | 54/54, 55/55 and 100/100 |
| Production browser and protocol | 13/13, including the server-provided answer assessment and source inspection |
| Original offline AI evaluation and independent routing | 60/60, 38/38 discovery and 24/24 confirmation |
| Frontend and bridge production builds | Both passed, including TypeScript |
| Wheel and local MCP | Installed-wheel startup, pairing, synthetic read and MCP lifecycle passed |
| Static analysis and whitespace | Changed and new Python files passed Ruff. Backend-wide Ruff retained 25 pre-existing findings. Tracked and untracked whitespace checks passed. |

The 384-run workload again produced 300 completions, 72 cancellations and 12 terminal fixture failures. All 24 excess submissions were refused. There were 324 provider calls including 12 deliberate successful internal retries. Jobs, in-flight identities and open history transactions returned to zero after each batch. Three application lifespans drained their tasks. This workload exercises execution reliability separately from the retrieval measurements. I10 remains resolved for matching retained identities. No live model qualification was performed. [Final workload measurements](llm-os/evals/p61/workload.json)

## Reproducing the measurements on Windows

From the repository root with the existing environment, use a fresh output location to preserve all recorded attempts. The confirmation command below reproduces the frozen experiment. The ablation and regression outputs are distinct.

```powershell
$py = (Resolve-Path llm-os/.venv/Scripts/python.exe).Path
$dest = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))
& $py -I -X utf8 llm-os/evals/p6_review/review.py grounding --output (Join-Path $dest 'original.json')
& $py -I -X utf8 llm-os/evals/p61/evaluate.py regression --lexical-only --output (Join-Path $dest 'lexical.json')
foreach ($split in 'regression','confirmation') {
    & $py -I -X utf8 llm-os/evals/p61/evaluate.py $split --output (Join-Path $dest "$split.json")
    if ($LASTEXITCODE) {throw "Evaluation failed for $split"}
}
& $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py grounding
& $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py grounding --reverse
```

The independent Phase 6 review contains the full offline regression commands. The database upgrade test additionally exercises keyed replay after reopening a synthetic v4 database, and the multi-passage test checks exports, stale spans and cascading deletion. [Full suite commands](PHASE6_INDEPENDENT_REVIEW.md#reproducing-the-review-on-windows)

## Phase 9 retrieval work

Build a separately authorized hybrid retrieval experiment over the existing versioned passage IDs. Compare lexical, semantic and fused rankings at the same K and context budget on a disjoint, stratified multilingual set. Include semantically similar wrong projects, competing versions, true missing facts and negated claims. Measure recall, source-bound precision, false abstention, unrelated claims, latency and memory. Any future embedding index must follow the existing workspace scoping, invalidation and deletion lifecycle. Similarity can nominate candidates. Quotation, authority and conflict checks still belong on the answer path.

## Engineering interview questions

- **Why can perfect citation validity coexist with a wrong answer?** A reference can open to exactly the stored bytes while those bytes answer another question. R60 originally had three such references.
- **Why examine retrieval separately from the answer gate?** With unchanged candidates the new assessor still missed every original conflict. Once both sides reached the gate, the values could be compared.
- **Why preserve more than one receipt per file?** A deadline and an owner can appear in distant indexed spans. Both must remain inspectable and both must pass replay validation.
- **How do you choose between a draft and a revision?** Show their scoped statements and the conflicting values. File modification time cannot establish who approved a change or which statement governs.
- **What does the confirmation failure add to a passing regression target?** It isolates two cases where retrieval had all the evidence and application code still assigned the wrong factual status.

Suggested future commit subject: `feat: ground saved document answers in scoped facts and versioned passage evidence`.
