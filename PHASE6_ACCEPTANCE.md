# Final Phase 6 acceptance review

27 December 2026 · Windows · single-owner paired desktop · deterministic offline providers

**PHASE 6 VERIFIED — READY FOR PHASE 7.** P06.01, P06.02 and P06.03 passed the scoped offline acceptance review. The final correction resolves the two confirmed interpretation defects. The original labels, scorers and earlier measurements remain available. [Initial independent review](PHASE6_INDEPENDENT_REVIEW.md) · [Phase 6.1 evidence](PHASE61_GROUNDING.md)

## Four investigated cases

| Case | Root cause and action | Final observation |
|---|---|---|
| C11, ownership | Independent searches for every relation matched both *in charge of* and its embedded *charge*. A single pass now consumes each relation span. Person questions look for the requested actor relation, and coordinated clauses retain their own intents. Explicitly excluded attributes are omitted. | The response cites Emil as the Willow application owner and returns `supported`. It makes no assertion about a missing fee. A deliberate owner-and-fee request still requires both facts. |
| C27, completion conflict | Parsing *completion status* left *completion* among the required subject words. Both retrieved Sable passages were rejected. The interpreter now consumes the entire attribute and binds each state assertion to its subject and stated period, stage or version. | The response cites the register reporting *pending* and the register reporting *complete*, identifies the disagreement and leaves authority unresolved. |
| C12, deadline | The grant memo reached the selector. *Applications* was an additional required subject token even when the named grant appeared alongside its explicit deadline. | The scoped deadline check now accepts the Alpine grant deadline of **8 June**. The development counterexample rejects a different milestone, the appeal deadline. |
| C34, corroborating citation | Both documents explicitly place the survey at Wind Pier. The original document also gives the requested fee. The question specifies no citation count, while the scorer requires exact equality with its labelled source set. | Both citations are kept. The second statement corroborates the location, though its extra weekday can distract. The frozen scorer continues to mark the case incorrect. |

The ordinary search endpoint, admission service, permission boundaries, SQLite schema and model-call budget retain their existing contracts. The production change is confined to relation interpretation and comparison of quoted statements. A status assertion represents possible task states. For example, work can be blocked while in progress. For one subject and scope, incompatible possibilities produce `conflicting`; explicit differences in stages, dates or versions retain separate accounts. An unknown status without a concrete assertion yields insufficient evidence. Negation keeps its polarity and the original quotation. Source identity and byte/span revalidation still run through the existing receipt path. [Architecture diagram](EXECUTION_ARCHITECTURE.md#final-grounded-saved-turn-path) · [Interpreter](llm-os/nanobot/session/grounding.py) · [Status claims](llm-os/nanobot/session/status_claim.py)

## Frozen evaluations

| Metric | Phase 6.1 | Final |
|---|---:|---:|
| Original 60, unchanged historical scorer | 57/60 | 57/60 |
| Original 60, source-bound scorer with clarification as its own state | 58/60 | 58/60 |
| Original false abstentions | 2/44 | 2/44 |
| Original missing-information / complete conflict answers | 15/15 and 5/5 | 15/15 and 5/5 |
| Original relevant / resolvable citations | 52/52 and 52/52 | 52/52 and 52/52 |
| Earlier 44-case confirmation | 40/44 | **43/44** |
| Earlier confirmation false abstentions | 2/34 | **0/34** |
| Earlier confirmation complete status or other conflicts | 5/6 | **6/6** |
| Earlier confirmation retrieved required sources | 42/42 | 42/42 |
| Earlier confirmation labelled relevant / resolvable citations | 39/40 and 40/40 | 42/43 and 43/43 |
| Fresh 27-case confirmation | Frozen before implementation | **27/27** |

The 44-case pre-change run reproduced the four known misses. The final run improved three cases without changing the expected source set. The two original exploratory multilingual questions still lack supported answers. The historical and source-bound scorers also treat the original clarification case differently. Neither score has been substituted for the other. [Before 44](llm-os/evals/p6_final/before-44.json) · [Final 44](llm-os/evals/p6_final/existing-44.json) · [Historical scorer, 60](llm-os/evals/p6_final/original.json) · [Source-bound scorer, 60](llm-os/evals/p6_final/regression.json)

The fresh evaluation has 27 questions across 17 synthetic files. It passed 20/20 supported, 1/1 partial, 2/2 conflicting and 4/4 insufficient-evidence cases. All 27 expected question/document associations were retrieved and all 27 emitted references resolved to labelled relevant passages. There were zero false abstentions among 23 questions with evidence. The cases include similar project names, ownership, fees, both attributes, corroboration, deadline paraphrases, historical statements and stage changes. The 32 added development regressions use separate examples. The scorer and production code share no labels. These are single-session, prelabelled tests with an eager quotation fixture. They measure application controls rather than independent human judgment or live-model selection quality. [Frozen cases](llm-os/evals/p6_final/fixtures/confirmation.json) · [First scored result](llm-os/evals/p6_final/final-27.json) · [Development regressions](llm-os/tests/test_phase6_final_grounding.py)

**Evaluation integrity.** A result-path collision temporarily replaced the new input with the earlier 44-case output. The digest guard stopped execution before scoring the new set. The output was retained under its own name, and the restored input matched its pre-implementation SHA-256, `93b3101d97861ac3eb6df71c0d6dccccffb12b456ec4663942255e91dd70da7b`. The same digest is recorded by the successful verifier. There was no change to labels or application tuning after seeing the holdout result.

## Acceptance coverage

The original 25 scenarios retain their per-test assertions in the independent review. This crosswalk records what the final acceptance run exercises. The two formerly partial rows, 18 and 19, also use all three grounding datasets. [Original 25-row traceability matrix](PHASE6_INDEPENDENT_REVIEW.md#acceptance-traceability)

| Original rows | Controls under qualification | Evidence on the final implementation |
|---|---|---|
| 1–5 | Normal completion, duplicate identity, concurrent duplicate, changed-input conflict, slow timeout and retry | Paired workflow suite checks terminal rows, actual provider calls, retained IDs and typed errors. |
| 6–11 | Queue overload, queued/active/repeated cancellation, browser reconnect and server restart | Limits reject excess work. Cancelled queued work never starts. Reconnect and repeated recovery retain one run and one terminal event. |
| 12–17 | Pending approval cancellation, competing approvals, stale target, rejected edit, approved edit and uncertain outcome | Rehearsal tests compare exact bytes and executor calls. Crash tests inspect the file on restart before accepting a durable outcome. |
| 18 | Grounded answer | The earlier holdout's owner, deadline and state disagreement resolve to current source bytes. Both sides of the disagreement are shown. Multi-passage receipts and changed sources retain their checks. |
| 19 | Missing evidence | Original negatives, positive/negative paired examples and fresh missing cases distinguish missing information from a supported or conflicting claim. |
| 20–25 | Workspace isolation, conversation ordering, resource cleanup, shutdown, late provider response and legacy compatibility | Workspace separation, retained keys, joined workers, terminal-state guards, lost-response recovery and compatible endpoint tests retain their existing coverage. |

**P06.01** covers authenticated bounded admission and request deduplication for retained keys. **P06.02** covers read-and-cite, truthful answer status and the supervised edit workflow. **P06.03** covers cancellation, uncertain effects and restart reconciliation. The qualified editing surface is the application-owned rehearsal workspace.

## Regression and performance results

| Final verification | Result |
|---|---|
| Entire backend | 474 passed, one existing optional Matrix skip |
| Grounding, including the 13 Phase 6.1 regressions | 45/45 in normal and reverse order |
| Original execution workflows and independent reliability regression | 21/21 and 12/12, both orders |
| Phase 5 memory, context, database, retrieval and citation tests | 36/36, both orders |
| Abrupt-process interruption and recovery | 5/5 |
| Permission checks, agent reliability and provider/tool/API contracts | 54/54, 55/55 and 100/100 |
| Browser and protocol | 13/13 |
| Original offline AI and independent routing | 60/60, 38/38 and 24/24 |
| Production builds, packaging and local MCP | Frontend and bridge built. Installed-wheel startup, pairing, synthetic read and MCP passed |
| Static and whitespace checks | All changed and new Python files passed Ruff. The full backend tree retains 25 existing findings. Tracked and untracked whitespace checks passed |

**Performance.** In the same-session 44-case comparison, retrieval p50/p95 was 5.340/7.191 ms before and 5.865/6.628 ms after. The maximum increased from 10.159 to 19.449 ms. Context p95 was 4.201 ms before and 4.741 ms after. Peak sampled process working set moved from 68.05 to 68.31 MiB. The new 27-case set had retrieval p95 of 6.366 ms. These short samples show timing variation and no sustained throughput or resource regression in the tested workload.

The 120-run sampler again produced 80 completions and 40 cancellations. Submission, equivalent retry, cancellation acknowledgement and cleanup p95 were 8.291, 3.492, 11.411 and 20.522 ms. The separate 384-run test had 300 completions, 72 cancellations, 12 terminal fixture failures, 24 predictable overload refusals and 324 provider calls including transient retries. Each batch drained its jobs, in-flight identities and history transactions. Submission p95 was 11.507 ms versus 15.786 ms in Phase 6.1. These are local fixture measurements. [120-run evidence](llm-os/evals/p6_final/timing.json) · [384-run evidence](llm-os/evals/p6_final/workload.json)

## Checkpoint and Phase 7 prerequisites

The checkpoint candidate is the accumulated Phase 6 working tree on `main`, based on Phase 5 commit `36eff3ec1f347578285c142f8bef18752f73d4c0`. The configured origin matches `amitkumar908/LLM-Operating-System`. The candidate contains source, regression tests, synthetic data and reports. Ignore-rule spot checks covered private SQLite databases, journals, backups, environment files and build output. A scan of candidate files found zero private-key-header, GitHub-token or API-key format matches. This was a local preparation review. The index remained empty and the remote was untouched.

Recommended commit subject: `feat: implement durable desktop workflows and source-grounded document answers`.

The engineering prerequisites for Phase 7 are satisfied. Checkpoint creation, pushing the checkpoint and starting Phase 7 await the owner's separate instruction. P04.03 remains a Phase 10 release prerequisite.

## Engineering limits

The parser handles explicit textual assertions. Compound coordination, implied subjects, arbitrary paraphrases, domain-specific status definitions and implicit timelines can exceed its vocabulary and scope rules. It cannot determine which organization or document is authoritative from a file modification time. Grounding remains bounded to three current candidate passages, and a model may fail to select a relevant quotation. Phase 9 can compare lexical and semantic candidate retrieval on a new multilingual set at the same context and resource budget. Preserve the existing evidence, permission, deletion and replay checks. P04.03 stays mandatory at P10.02 on the integrated release candidate.

## Reproduction

Use the installed project interpreter from the repository root. Keep inputs and outputs in separate directories. The historical commands in the linked Phase 6.1 report cover the remaining builds and regression suites.

```powershell
$py = (Resolve-Path llm-os/.venv/Scripts/python.exe).Path
$dest = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))
& $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py grounding
& $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py grounding --reverse
& $py -I -X utf8 llm-os/evals/p6_review/review.py grounding --output (Join-Path $dest 'original.json')
foreach ($s in 'regression','confirmation') {
    & $py -I -X utf8 llm-os/evals/p61/evaluate.py $s --output (Join-Path $dest "$s.json")
}
& $py -I -X utf8 llm-os/evals/p6_final/verify.py --output (Join-Path $dest 'final-27.json')
```
