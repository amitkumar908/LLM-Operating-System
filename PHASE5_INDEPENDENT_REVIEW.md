# Independent Phase 5 engineering review

**PHASE 5 VERIFIED — READY FOR PHASE 6** · 27 December 2026

The working tree adds durable conversation identity, transaction-backed memory and opt-in lexical retrieval to Phase 4 checkpoint `9adf9f469c204061c6cfe3845f63a9901fe6cc4f`. Independent probes found nine reproducible failures in the developer-verified implementation. All nine have passing regression checks. The review verifies the local, single-owner engineering contract. General answer accuracy and real-model memory fidelity remain unqualified. P04.03 remains mandatory at Phase 10. Phase 6 requires separate owner authorization.

## Baseline reproduction

Before changing application code, the full backend passed 377 tests in 16.40 s with the optional Matrix skip. The 17 Phase 5 tests passed, alongside 54 permission, 55 reliability and 100 provider/execution/tool contract checks. The original offline evaluation scored 60/60, independent routing 38/38 and 24/24, and the browser suite 10/10. Both production builds, the installed wheel and the local MCP child passed. Backend-wide Ruff reproduced the 25 existing findings.

The eight-document frozen evaluation reproduced 9/10 document recall, 9 relevant documents among 13 results, 13/13 resolvable citations, and 1/2 correct empty results. Its median FTS5 query time was 2.99 ms here, versus 3.64 ms in the developer report. The reviewed code scored 9/10 recall, 9 relevant documents among 10 returned, 10/10 resolvable citations and the same 1/2 correct empty rate at 3.21 ms median. The earlier labels are paths. Only the new benchmark independently labels supporting lines. [Unchanged developer evidence](llm-os/evals/reports/phase5.json) · [Independent baseline replay](llm-os/evals/p5_review/original-replayed.json) · [Reviewed replay](llm-os/evals/p5_review/original-reviewed.json)

## Findings and corrections

| Severity | Reproduced behavior and root cause | Correction and verification |
|---|---|---|
| High | After forgetting a fact, a surviving user prompt could feed that content back into a new summary. Deleting the summary reset its cursor to zero. | Persist a context cutoff and enforce it in both recent turns and summary input. Purge invalidated assistant/tool data when removing a source. Sentinel tests reopen the database and inspect context, exports, summaries, receipts and search. Original authored transcripts remain available under the documented retention policy. |
| High | A deleted high message ID could be reissued. A client continuing from an earlier cursor missed the new message. | Transactional v1→v2 migration retains IDs and enables SQLite AUTOINCREMENT. Test deletes the latest derived answer, submits again and pages from the old cursor. |
| Medium | Applying LIMIT before filtering inaccessible source history could return an empty page even when a later authorized prompt existed. | Continue within the snapshot past filtered rows. Verify a one-record page with an unavailable source followed by a visible prompt. |
| Medium | Ordinary history and export requests tried to acquire a write lock to check expiry. A concurrent writer caused a timeout even when nothing had expired. | Serve from one read snapshot, taking a writer only for actual expiry. An export during an uncommitted two-table update sees the entire prior state. A later export sees the entire new state. |
| Medium | The store lease could close while a transaction still owned its connection. A late callback could initialize the store again. | Track admitted transactions, drain them off the asyncio loop during final shutdown, then reject late operations. A second runtime recovers the committed write. |
| Medium | An indirect deadline question could lose the document reference. The matcher missed “does it mention” and topical follow-ups. | Recognize referential phrases and bounded word overlap with the last eligible tool observation. A source chain binds across a deadline question, pending tasks and a request to summarize them. Negation and explicit topic changes remain excluded. |
| Medium | Legacy assistant calls with null content were rejected. Tool observations lost correlation data, and explicit legacy message IDs were only used for deduplication. | Preserve the safe tool-call projection, observation ID/name, timestamp and legacy record ID. A Unicode fixture with two equal strings under distinct IDs recovers four ordered records. Repeat import adds zero. |
| Medium | A finalization call could keep the run in the running state while appending data and incrementing the conversation revision. | A database trigger enforces the running-to-terminal transition. The invalid transition rolls back. Terminal rows cannot be reopened through a status update. |
| Medium, storage contract | SQLite rowid tables allowed a null TEXT primary key from an internal SQL write. Ordinary API creation already generated IDs. | Schema v3 checks existing rows and guards inserts and updates on the four affected keys. The migration preserves referential integrity without rebuilding the parent tables. A direct missing-key insert and clearing a committed key both fail. |

A separate browser test uncovered an old selection that pointed into a different workspace. The Terminal now clears that selection when the paired API returns 404. It shows the reason and leaves the new workspace empty. The same end-to-end test used two tabs, three application lifespans and the same loopback origin. It continued the original conversation after restart and checked the exact number of committed runs. Pairing in another tab retains the existing single-active-session semantics.

The principal implementation corrections are in `session/storage.py`, `session/continuity.py`, `session/import_legacy.py`, `session/retrieval.py`, `api/library.py`, `api/lifecycle.py` and the Terminal component. The independent tests live in `tests/test_phase5_review.py` and `tests/smoke/phase2.py`. The isolation runner now supports the Phase 5 subset and reverse collection order. The frozen corpus, scorers, scale runner and sanitized evidence live under `evals/p5_review` in the backend. The database, memory, retrieval and roadmap documents record the final decisions.

## Database, migration and concurrency assessment

The normalized schema separates conversations, ordered runs, messages, receipts, memory, import provenance, documents and chunks. FTS5 supplies the derived postings. A source receipt can describe a file outside the search index, which explains its logical reference to a path/version. Physical databases separate pinned roots within an OS profile. Random conversation and run IDs correlate work. The caller's UUID detects a repeated submission. Message IDs order durable events, and tool-call IDs associate proposals with observations. The transport request ID remains ephemeral. [Schema, keys, indexes and ER diagram](DATABASE_DESIGN.md)

- **Atomicity.** Forced failure on a cascading message deletion preserved an identical pre-operation export. An index replacement failed after deletion and partial reinsertion, and SQLite rolled back the document version, chunks and FTS postings. While the file contained changed bytes the old result was withheld. Restoring its original bytes made the original citation resolvable again. A capped SQLite database returned SQLITE_FULL and preserved the older title.
- **Consistency.** Each application connection enables foreign keys. A direct orphan insert failed. Partial uniqueness enforces one running request per conversation. Independent integrity checks returned `ok` and foreign-key checks returned zero violations. The schema upgrade retained ID 50 and assigned 51 on continuation. Creation and migration occur under the exclusive workspace lease.
- **Isolation.** Twelve concurrent creations produced twelve distinct IDs. Two writers using one memory revision yielded one committed correction. Two concurrently active conversations received only their own results. Deleting one during provider execution prevented its late reply from recreating it. Concurrent consolidation produced one committed summary. Cancelling a later draft retained the old summary and watermark. Readers saw coherent snapshots across updates, and the existing one-second writer timeout remained bounded.
- **Durability.** Terminating a disposable child during an active SQLite write recovered one committed prompt, zero uncommitted replies, one interrupted run and zero replays. A SQLite backup restored in a separate directory yielded the same export. The operating system and filesystem still govern physical durability. [Crash and integrity evidence](llm-os/evals/p5_review/original-reviewed.json)
- **Migration.** Fixtures include empty files, missing metadata, malformed JSON, a truncated last row, duplicate IDs, repeated text with distinct IDs, long records, Unicode, Markdown and existing destination data. Injected failure during import left no partial conversation. Retrying succeeded. Source bytes stayed unchanged. Two workspace databases imported identical filenames and legacy IDs independently. Explicit deletion followed by restart did not automatically re-import a conversation.
- **Lifecycle.** Verified logical deletion covers messages, dependent run output, memory, summary, chunk/posting, receipt and export visibility. Expiry and source removal were checked after reopening the file. A historical transcript can retain a user's own prompt. A separately approved fact, a backup or a user-exported copy has its own lifetime. SQLite free pages and OS snapshots may retain bytes. Recognizable credential patterns are excluded. Arbitrary unlabeled secrets cannot be reliably identified. Repository ignores cover local DBs, journals, named backup formats, workspace directories and disposable evaluation locations.

The main read paths now batch receipt/message queries. The page query uses the existing composite run and message indexes in order. The reviewed plan has two bounded index searches and no temporary ordering tree. The small conversation-picker scan and creation-time sort remain. No new performance index was justified. AUTOINCREMENT adds sequence bookkeeping for cursor correctness. The complete table-by-table assessment and migration procedure are in [DATABASE_DESIGN.md](DATABASE_DESIGN.md).

A further regression in the **review candidate** was caught with a controlled file-edit interleaving. A stale top match initially set the coverage threshold and suppressed a weaker, currently readable result. The threshold now comes from the strongest candidate that passes the fresh source check. The test pauses indexing after reading the old bytes, edits the file, queries during the write, and checks both the stale interval and the refreshed index. Removing a two-term match leaves a valid one-term candidate available. This correction used a separate lifecycle fixture.

## Retrieval evidence

The frozen corpus contains 65 synthetic documents in 12 subject areas and 96 queries. Development and confirmation each contain 48 questions, with distinct subject areas and 12 missing-information questions each. Documents include duplicate copies, overlapping filenames, dated drafts, current calendars, acronym/measurement pairs, misleading workshops and shipping records, Hindi text, and multi-chunk manuals. A separate lifecycle test changes and restores source versions. A separate 1,200-line fixture verifies a hit near the end of a longer document.

A relevant document must contain a line that supplies the requested fact. Both conflicting dates count for a comparison. Each physical duplicate with the fact has a document label even though the runtime deliberately emits only one copy. A passage earns credit only if its returned line range contains the labeled line. A common project name suffices for neither judgment. The runner validates the frozen manifests before scoring. Shapes repeat across subject areas, so 96 rows do not represent 96 independent language patterns. Several paraphrases retain a shared project name. Success on those questions cannot establish synonym understanding. [Documents](llm-os/evals/p5_review/documents.json) · [Development judgments](llm-os/evals/p5_review/development.json) · [Confirmation judgments](llm-os/evals/p5_review/confirmation.json)

**Selection on development only.** The original uses an OR query, BM25 and one hit per document/version. The reviewed candidate removes common function words and orders the bounded shortlist by distinct query-term coverage, then lexical score. All candidate text remains behind the existing permission and byte/version validation. With two matching terms both are required to survive filtering. With at least three, a runner-up may miss one. A stricter trial dropped development recall from 42/44 to 39/44 and was discarded. The retained rule achieved 42/44 with 42 supporting passages among 99 returned, up from 42/144. The confirmation report was scored after locking that rule. A separate replay of the original FTS5 rule reproduced every stored per-query path/span and metric on both splits.

| Confirmation metric | k=1 before → after | k=3 before → after | k=5 before → after |
|---|---:|---:|---:|
| Document Precision@k, fixed slots | 33/48 → 33/48 | 42/144 → 42/144 | 42/240 → 42/240 |
| Document Recall@k, micro | 33/43 → 33/43 | 42/43 → 42/43 | 42/43 → 42/43 |
| Sum of individual recalls / answerable queries | 31/36 → 31/36 | 35.5/36 → 35.5/36 | 35.5/36 → 35.5/36 |
| MRR truncated at k | 33/36 → 33/36 | 34.5/36 → 34.5/36 | 34.5/36 → 34.5/36 |
| Binary nDCG@k, sum / answerable queries | 33/36 → 33/36 | 34.453/36 → 34.453/36 | 34.453/36 → 34.453/36 |
| Supporting passages / passages returned | 33/48 → 33/48 | 42/144 → 42/97 | 42/240 → 42/135 |
| Valid current citations / returned | 48/48 → 48/48 | 144/144 → 97/97 | 240/240 → 135/135 |
| Answerable queries with supporting evidence | 33/36 → 33/36 | 36/36 → 36/36 | 36/36 → 36/36 |
| Correct empty responses on absent facts | 0/12 → 0/12 | 0/12 → 0/12 | 0/12 → 0/12 |

For a query q, let G be its labeled documents, H its top-k results and R the number of distinct relevant returned documents. Fixed-slot precision is ΣR/(k × number of all queries), also the macro fixed-slot precision because every denominator is k. Micro recall is ΣR/Σ|G|. Macro recall averages R/|G| over answerable questions. MRR averages the reciprocal rank of the first relevant result, using zero on a miss. Binary DCG sums 1/log2(rank+1) over relevant ranks. Divide by the same sum for ideal ranks 1 through min(k,|G|), then average over answerable questions. The raw reports retain full precision and every returned path/span.

Passage precision uses the supporting-line test and divides by actual returned passages. Document precision among returned results tests only the path. These independent judgments happened to give the same counts in this corpus. Evidence coverage counts answerable questions with a supporting passage. Citation validation reopens the source, verifies its digest, compares the exact lines against the independent document fixture and resolves the application-issued reference. Empty-label queries count towards fixed-slot precision and the no-result metrics. They are excluded from division by relevant-document counts and rank averages. False-positive query rate is the fraction of empty-label questions with any hit, **12/12** in confirmation. There is no combined F1 or inferred answer-accuracy score.

The 47 removed confirmation passages at k=3 were irrelevant. Abstention remains weak when question and document share an entity but the requested detail is missing. “Matching passages” presents excerpts. Optional bounded quote selection verifies literal text. Human judgment or a separately qualified answerer is needed to establish that a passage answers the question. [Before](llm-os/evals/p5_review/before-confirmation.json) · [After](llm-os/evals/p5_review/after-confirmation.json) · [Metric implementation](llm-os/evals/p5_review/ranking.py)

## Scale, cost and responsiveness

Measurements used the existing Windows 11, Ryzen 7 5800HS, 16 GB laptop, Python's local SQLite 3.54.1 and synthetic temporary files. Larger workloads use separate scopes of at most 125 files each, within the production cap of 128. Search timings are per authorized scope. There is no cross-workspace query. “First” means the first application query after setup. The OS file cache was not flushed. Timing comes from single runs on a shared laptop, including other local verification activity. Raw reports contain sample counts, medians, nearest-rank p95 and maxima. [Before](llm-os/evals/p5_review/scale-before.json) · [After](llm-os/evals/p5_review/scale-after.json)

| Documents / scopes | Total build, ms | First query median, ms | Warm query n / median / p95 / max, ms | Incremental one-file median, ms | All DB bytes |
|---|---:|---:|---|---:|---:|
| 10 / 1 | 30.2 | 2.87 | 12 / 1.79 / 1.99 / 1.99 | 11.35 | 131,072 |
| 100 / 1 | 317.2 | 2.95 | 12 / 1.91 / 2.05 / 2.05 | 6.56 | 196,608 |
| 500 / 4 | 1946.1 | 2.96 | 48 / 1.88 / 2.15 / 2.26 | 7.61 | 851,968 |
| 1,000 / 8 | 3257.8 | 2.92 | 96 / 1.83 / 3.38 / 4.03 | 7.49 | 1,703,936 |

| Seeded messages | Latest 50 median before → after, ms | After p95 / max, ms | Two-commit turn median before → after, ms | Context median before → after, ms |
|---:|---:|---:|---:|---:|
| 100 | 1.778 → 1.162 | 2.044 / 2.044 | 9.275 → 10.292 | 1.701 → 1.183 |
| 1,000 | 2.675 → 1.168 | 2.033 / 2.033 | 9.410 → 10.365 | 1.792 → 1.197 |
| 10,000 | 12.172 → 1.151 | 2.384 / 2.384 | 9.735 → 9.972 | 1.735 → 1.199 |

Each history level has 15 page and context samples and 12 real two-commit insertions. The 10,000-message page fell from 29 SELECTs to 4. Context fell from 37 to 7. That workload's DB occupied 3,272,704 bytes after review, including seeded and measured turns and earlier workload levels. Initialization for that shared history database took 7.33 ms. Across the eight 125-document scopes, median initialization was 7.02 ms. The 32-file refresh responsiveness probe completed three rebuilds while servicing health requests. The 5-ms timer plus ASGI health round trip had 23 samples, median 13.61 ms, p95 19.68 ms and max 22.99 ms. The whole benchmark process peaked at 63,725,568 bytes of Windows working set. Model RAM, browser RAM and network latency are outside this measurement.

SQLite ordered-index seeks cost approximately O(log N + traversed rows). Hidden/revoked events can increase rows traversed. Context is bounded to 16 completed eligible runs and four matched memories. FTS query cost depends on posting lengths, BM25 scoring and candidate ordering. The additional coverage pass tokenizes at most 16 × k shortlisted chunks for a requested k, then orders them. Each successful citation also reads and hashes the bounded source bytes. Fallback scans the bounded indexed text. Corpus storage grows with document text, chunks and postings. Searching the 1,000-document aggregate took 1.65 ms before review and 1.83 ms after review, median per scope on the single-term workload. The measured benefit of the ranking change is relevance on natural-language queries.

## Semantic retrieval decision

**B. Add a later optional semantic retrieval experiment.** Keep SQLite FTS5/BM25 as the production baseline. The unresolved synonym miss and the many false-positive passages justify testing semantic candidates. The evidence does not justify adding another runtime now.

| Option | Role and incremental cost |
|---|---|
| FTS5 / BM25 | SQLite stores token postings. BM25 is a lexical ranking method. Both are already measured locally and share transactional deletion. |
| Dense vectors / flat FAISS | An encoder produces vectors. A flat numeric index performs similarity search. At 1,000 chunks × 384 float32 dimensions, raw vectors consume about 1.46 MiB on disk and in RAM before metadata. An exact scan performs about 384,000 component comparisons per query. FAISS adds native packaging and separate metadata/ACL reconciliation. |
| HNSW | Approximate neighbor-search graph over vectors. Sixteen 32-bit neighbor IDs add at least 64 bytes per node for one layer, before other links, levels and allocator overhead. Build and recall depend on graph parameters. Rebuilding after revocation needs verification. |
| ChromaDB | A collection, persistence and query layer, potentially backed by a vector index. Operating two persistent stores adds version, consistency, deletion and recovery work. The vector payload calculation still applies. |
| Hybrid with reciprocal rank fusion | Retrieve independently, then sum 1/(constant + rank) across lists. It preserves opportunities for exact dates/names and paraphrases without requiring equal score scales. Revalidate all fused candidates through the existing authority and citation checks. |
| Reranker | A separate relevance model scores query/passage pairs from a shortlist. Encoding, extra dependencies and per-query latency scale with the number and length of pairs. It cannot recover a document neither candidate generator found. |

For planning, a 25-million-parameter encoder requires about 95 MiB of float32 weights or 24 MiB for one byte per weight, before runtime, activations, cache, tokenizer and file overhead. At a hypothetical measured throughput of 20 chunks/s, 1,000 embeddings would take 50 s. If one query encoding takes 50 ms, hybrid latency is already at least 50 ms before validation and fusion. These are sizing examples, not measurements of an installed encoder. CPU contention with Ollama must be measured on this laptop.

For a separately approved Phase 9 experiment, freeze fresh paraphrase, hard-negative and multilingual questions with fewer shared entity cues. Proposed acceptance targets are at least +10 percentage points in paraphrase Recall@3, at most 2 points lost in exact-match recall, at least 50% fewer false-positive missing-fact queries, zero cross-workspace or stale-current citations, p95 ≤150 ms for retrieval including encoding, and ≤512 MiB additional peak working set. Measure incremental indexing, deletion and restart as well as steady-state query latency.

## Final regression, handoff and reproduction

| Check | Reviewed result |
|---|---|
| Backend | 396 passed in 16.21 s, one optional Matrix skip |
| Phase 5 | Original 17 plus 19 independent tests, 36/36 in normal order and 36/36 in reversed collection order |
| Prior subsystems | 54/54 permissions, 55/55 agent reliability, 100/100 provider/execution/tool contracts |
| Original offline evaluation and independent routing | 60/60, 38/38 discovery, 24/24 confirmation |
| Browser/protocol | 11/11, including same-origin restart, multi-tab selection and workspace switching |
| Distribution | Frontend and bridge production builds passed. Installed wheel exercised saved conversation and search. Local MCP smoke passed. All 95 installed dependencies compatible. |
| Static and Git checks | Changed Python files and critical rules passed. Repository-wide backend Ruff retains 25 pre-existing findings. Tracked and untracked whitespace checked. |

The original 17 tests exercised all 14 published acceptance categories but missed cursor reuse, partial pages, reconstruction after forgetting, ordinary reader/writer overlap and import call correlation. The original budget test calls the real fitter. It does not establish semantic completeness. Original browser and backend restart checks were separate. The new browser check performs continuation through a real restarted server. Remaining debt includes lexical-only abstention, bounded-English follow-up heuristics, provisional summaries, conversation-picker offset pagination, plaintext owner-local storage, and single-runtime operation. Owner-authorized restore can bring back older state. The repeated templated benchmark is insufficient to qualify real users' semantic workflows.

Run from the repository root with the installed toolchain. Reports below go to the temporary directory. The retrieval runner refuses changed frozen manifests.

```powershell
$py = (Resolve-Path llm-os/.venv/Scripts/python.exe).Path
& $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py core
& $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py phase5 --reverse
& $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py permissions
& $py -I -X utf8 llm-os/evals/p5_review/ranking.py --split confirmation --original-fts --output "$env:TEMP/p5-before.json"
& $py -I -X utf8 llm-os/evals/p5_review/ranking.py --split confirmation --output "$env:TEMP/p5-after.json"
& $py -I -X utf8 llm-os/evals/p5_review/scale.py --output "$env:TEMP/p5-scale.json"
& $py -I -X utf8 llm-os/evals/phase5.py --output "$env:TEMP/p5-small.json"
& $py -I -X utf8 llm-os/tests/smoke/verify_phase3.py browser
& $py -I -X utf8 llm-os/tests/smoke/verify_phase4_install.py wheel
& $py -I -X utf8 llm-os/tests/smoke/verify_phase4_install.py mcp
```

Build the frontend before the browser suite. The original report includes the Node build and Phase 4 evaluation commands. The database guide gives a synthetic import and recovery walkthrough. [Build and verification commands](RETRIEVAL_EVALUATION.md#windows-verification) · [Recovery procedure](DATABASE_DESIGN.md#import-backup-and-rollback)

**Interview questions**

- **Why did an ordered primary key lose a turn?** SQLite could reuse a deleted row's largest ID. The client had already advanced past that ID. AUTOINCREMENT preserves a high-water mark for previously committed values.
- **Why did reads contend with a writer?** Every page attempted an expiry cleanup with an immediate write transaction. Checking expiry in a read snapshot allows ordinary readers to see committed data while a writer prepares its next commit.
- **How can all citations be valid but passage precision be 43.3%?** The validator proves where each excerpt came from. The independent line labels ask whether it supplies the requested fact. At k=3 those checks passed for 97/97 and 42/97, respectively.
- **Why can forgetting require a cutoff?** Removing a derived summary alone leaves its old inputs eligible. A persisted cutoff prevents automatic reconstruction and retains the user's original transcript for inspection.
- **What changed the large-page query time?** The query can traverse existing composite indexes in output order and batch source checks. `EXPLAIN QUERY PLAN`, counted SELECTs and timings independently corroborate the change.

**Recommended future commit subject** — `feat: add verified workspace-scoped memory and evidence-checked local retrieval`.

**Phase 6 prerequisites.** Obtain owner acceptance and explicit implementation authorization. Carry forward stable run and client IDs, bounded writer waiting, source validation and the fail-closed recovery contract when designing task orchestration. Document cancellation and uncertain external outcomes before adding replay. Live qualification remains a mandatory Phase 10 release condition under P04.03 and P10.02.
