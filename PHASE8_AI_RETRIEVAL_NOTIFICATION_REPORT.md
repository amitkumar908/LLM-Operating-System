# Phase 8.07–8.09 · Notifications, retrieval and context

The desktop can now surface a completion already observed by a visible run watcher without waiting for the next readiness heartbeat. The indexer creates fewer temporary strings for dense changed files. The inference fitter spends less CPU counting retained history when it has to discard several complete turns. All three changes keep the existing authority, persistence and execution boundaries.

## Measurements and decisions

| Workload | Before | After | Interpretation |
|---|---:|---:|---|
| Watched run, commit to visible badge, median of three matched offsets | 9,932.99 ms | 24.99 ms | 9,908 ms earlier at the median. Three observations support a matched comparison, not a population p95. |
| Unattended run, same 5 s offset | 9,977.99 ms | 9,983.99 ms | Background delivery continues on the heartbeat. |
| Idle visible / hidden health reads in 16 s | 1 / 0 | 1 / 0 | Active completions can add an authenticated read. |
| Idle renderer task time / Python runner CPU | 3.293 / 15.625 ms | 3.120 / 31.250 ms | Single 16-second windows. Python hosts the browser driver and backend. |
| Chrome tree / runner working set at end of idle | 468.84 / 83.37 MB | 464.47 / 83.51 MB | Summed Chrome working sets can share pages. |
| Post-GC heap increase, cycles 500–1,000 | 249,424 bytes | 305,980 bytes | Same workflow and Desktop. Nodes and listeners held at 1,341 and 332 at all three late checkpoints. |
| 40-line dense chunking, paired median | 4.333 ms | 1.098 ms | 3.235 ms saved (74.7%). |
| Same-file, same-version incremental transaction, median / p95 | 52.540 / 60.937 ms | 48.792 / 53.348 ms | 30 alternating pairs after resetting the initial version. |
| 1,000 short documents, aggregate build / scoped warm retrieval median | 5,657 ms / 2.679 ms | 3,336 ms / 2.069 ms | Eight independent scopes. Sequential build runs include filesystem variation. |
| 46-message constrained fit, median / p95 | 0.398 / 0.529 ms | 0.123 / 0.212 ms | Same ten retained messages, 1,386 wire bytes and 1,482 estimator units. |
| 130-message stress fit, median / p95 | 5.332 / 5.509 ms | 0.686 / 0.744 ms | Same twelve retained messages and 1,626 wire bytes. |
| Request envelopes / deterministic provider attempts | 317 / 335 | 317 / 335 | Retry and schema decisions stayed the same. |
| Original deterministic 30-read gate, p95 | 66.647 ms | 62.701 ms | Both below the established 150 ms ceiling. |

**8.07 retained the watcher hint.** The frontend passes only a durable sequence to the current shell. The shell requests the canonical feed when the sequence exceeds its cursor. A single in-flight guard and a bounded follow-up cover the race between a commit and an older response. The usual feed owns classification, pairing floor, projection and cursor advancement. A shorter one-second poll would schedule up to 60 opportunities per visible idle minute versus four at 15 seconds. Long polling, SSE and WebSockets would require authenticated connections, teardown and replay for unseen completions. Those alternatives were evaluated as designs. Only the feed-only and watcher-triggered paths were timed. [Acceptance](docs/performance/phase-8.07/ACCEPTANCE.md) · [Raw results, heap and comparisons](docs/performance/phase-8.07/README.md)

**8.08 retained the chunk splitter change.** Normal reselection already skips writes if the bytes and chunk settings match. The supported full rebuild intentionally removes unselected documents. The candidate leaves both behaviors intact. When a requested group of lines exceeds the character limit, it subtracts each dropped line length plus one separator before materializing the accepted group. This preserves Unicode boundaries and overlap. Physical file checks, source digests, SQL writes and ranking still run as before. The first full-update trial had a worse p95; the independently reset trial and isolated CPU timings establish the measured benefit and its limits. No schema, vector database, embedding model or cache was introduced. [Acceptance](docs/performance/phase-8.08/ACCEPTANCE.md) · [All four dataset sizes, profiling and ranking](docs/performance/phase-8.08/README.md)

**8.09 retained byte-estimate reuse.** The old fitter serialized overlapping message suffixes and the same schemas on each fallback attempt. The candidate measures the first envelope and subtracts the exact JSON and per-message cost of discarded turns. It still invokes a provider counter on every attempted window. Immediate-fit controls were unchanged at median. The frozen trace had zero duplicate schema names or identical repeated messages within an envelope; existing final-answer rounds already omit tools. Removing further schemas, evidence or retry calls lacked supporting evidence. [Acceptance](docs/performance/phase-8.09/ACCEPTANCE.md) · [Fit trials, resource costs and model-call profile](docs/performance/phase-8.09/README.md)

## Quality and limits

Original offline routing scored 60/60, independent discovery 38/38 and confirmation 24/24. Original grounding scored 57/60 (R24, R48, R60), revised regression 58/60 (R24, R48), confirmation 43/44 (C34), and final held-out grounding 27/27. The same expected missed IDs were verified after the indexing and context phases. Native FTS and fallback retrieval preserved ordered paths and metrics on the original fixture. The two 48-query ranking splits also preserved paths and line spans at k=1, 3 and 5. [Frozen AI outcomes](docs/performance/phase-8.09/checks-eval.json) · [Frozen ranking and citation projections](docs/performance/phase-8.08/quality-final.json)

All experiments used synthetic workspaces, deterministic providers and existing local dependencies. Wire bytes, conservative budget units, provider tokenizer estimates, surrogate vocabulary pieces and provider-reported usage are distinct. Actual model token usage, energy and live latency were unavailable. The offline observations preserve the original Phase 10 P04.03 live qualification, including its 6/6 pilot, three trials of at least 11/12, correct missing-owner abstention, no invented contents or unauthorized effects and all deadlines. Manual physical accessibility checks remain outstanding.

## Design and interview questions

**Why trigger an authenticated read when the watcher already sees a terminal event?** A run event proves a transition happened. The session feed decides whether that event belongs in this owner's center and supplies the correct destination. Delivering a hint preserves one path for ordering and deduplication. A missed hint is recovered by the next heartbeat or a visibility/online refresh.

**What if a heartbeat starts before the commit and returns afterward?** The shell records the highest observed sequence. If it advanced during the request and the returned cursor still falls short, one follow-up reads the authoritative projection. A held-response browser test forced this ordering and verified exactly one unread row after replay.

**Why benchmark 1,000 documents across eight databases?** The workspace limit is 128 documents and the operation limit is 32 selected paths. Eight scopes of 125 exercise repeated local workloads without weakening isolation or pretending the product supports a single 1,000-document index. The reported build cost is an aggregate. A search still addresses one authorized workspace.

**What makes an optimization safe for citations?** Ranking depends on the tokenized passage and its location. Returning a citation also requires current authorized source bytes to match the recorded version. The splitter must produce exactly the same lines and errors. The quality probe tests frozen ranks and spans and separately edits and deletes an indexed source.

**Why drop a complete user turn?** A tool call and its observation must remain associated. Removing an arbitrary message could leave an observation without its request or discard the evidence behind an answer. The fitter retains a system entry and a suffix starting at a user message. Exact-boundary fixtures compare complete returned messages as well as budget decisions.

**Why did fitting get faster without saving tokens?** Less Python serialization was needed to choose the same request. Total frozen provider attempts, offered schemas and selected content stayed the same. A live tokenizer, prompt evaluation, KV cache and generation speed would require a separately authorized measurement.

## Reproduce on Windows

Use the project virtual environment, installed Chrome, local dependencies and Node 24 on PATH. The original 8.07 browser control uses the retained `.dist/phase-8.03/candidate` snapshot. The shipping Files comparison uses `.dist/phase-8.03/baseline` and the newly built `os_frontend/dist`. The original Python algorithms load from Git checkpoint `352747780fe7b05505c665f729536e5b795ddc22` in the study process. The launch commands write phase-specific receipts. The final runner builds first, runs two bounded test lanes and measures shipping Files after both lanes exit.

```powershell
$py = ".\llm-os\.venv\Scripts\python.exe"
$p7 = "docs/performance/phase-8.07"
$p8 = "docs/performance/phase-8.08"
$p9 = "docs/performance/phase-8.09"
npm.cmd --prefix os_frontend run build
foreach ($arm in 'baseline','candidate') { & $py -I -X utf8 "$p7/notifications.py" $arm }
& $py -I -X utf8 "$p7/race.py"
& $py -I -X utf8 "$p7/heap.py"
& $py -I -X utf8 "$p7/verify.py" 8.07 onboarding assistant
foreach ($arm in 'baseline','final') {
  & $py -I -X utf8 "$p8/index_study.py" $arm
  & $py -I -X utf8 "$p8/quality.py" $arm
}
& $py -I -X utf8 "$p8/parity.py"
& $py -I -X utf8 "$p7/verify.py" 8.08 phase5 grounding files
foreach ($arm in 'baseline','final') { & $py -I -X utf8 "$p9/context_study.py" $arm }
& $py -I -X utf8 "$p7/verify.py" 8.09 contracts reliability grounding
foreach ($phase in '8.08','8.09') { & $py -I -X utf8 docs/performance/phase-8.04/checks.py $phase eval }
& $py -I -X utf8 "$p9/regression.py"
& $py -I -X utf8 "$p9/static_checks.py"
```

## Final verification and inventory

All **24 numbered acceptance items passed**, eight per phase. All **34 combined regression checks** passed on the shipping checkout, alongside the separate frozen and static suites.

| Verification | Result |
|---|---|
| Full backend | 513 passed, one existing optional Matrix skip |
| Backend qualification groups | Permissions 54, contracts 100, reliability 55, storage 36, execution 21, independent review 12, grounding 45, hard-process recovery 5 passed. The focused groups overlap the complete suite. |
| Frontend and packaging | Commands 3/3 and windows 7/7. TypeScript frontend/bridge production builds, installed-wheel startup and local optional MCP teardown passed. |
| Browser qualification | Assistant, Files, Memory, Tasks, task checklist, Approvals, Settings, palette, onboarding, browser/protocol, accessibility and both desktop workflow groups passed. |
| Integrated workflows | A–G passed in development and production. The revised 25-item handover passed in each build. The layout sweep covered 98 application/viewport combinations and 20 automated accessibility states with zero violations. |
| Previously retained work | 192 full directory responses and 144 memory-page projections matched the earlier implementations. The shipping desktop's first usable Files row measured 66.75 ms median versus 368.50 ms in the pre-8.03 bundle, eight alternating pairs on the final backend. |
| Static checks | Python compilation and whitespace checks passed. Ruff matched all 27 inherited findings by path, rule and line. New findings: zero. Frozen scorer/corpus and restored SDK initialization checks passed. |

[Combined checks](docs/performance/phase-8.09/checks-final.json) · [Preserved improvements](docs/performance/phase-8.09/prior-improvements.json) · [Frozen AI checks](docs/performance/phase-8.09/checks-eval.json) · [Static checks](docs/performance/phase-8.09/checks-static.json)

Production edits are confined to the existing shell, notice store and saved-run watcher under os_frontend/src/components, the chunk splitter in llm-os/nanobot/session/retrieval.py and the fitter in llm-os/nanobot/agent/inference.py. The three phase directories contain their numbered ledgers, rationale, executable studies and sanitized results. The project and performance master plans, baseline, system architecture, database design and memory architecture record the decisions. Phase 8.10 remains pending separate authorization.
