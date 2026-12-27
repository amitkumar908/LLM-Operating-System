# Phase 5 retrieval evaluation and engineering review

The final Phase 6 correction preserved the original 57/60 score, improved the existing confirmation set from 40/44 to 43/44, and passed all 27 new cases. The remaining exact-source miss includes a passage that independently corroborates the requested location. [Final qualification and evaluator limitations](PHASE6_ACCEPTANCE.md)

Phase 6.1 retains the ordinary lexical search API and adds passage reranking and extractive fact comparison for grounded runs. The following measurements remain the Phase 5 historical record. [Current grounding experiment and frozen confirmation](PHASE61_GROUNDING.md)

**Independent review, 27 December 2026.** Phase 5 passed fixture-based engineering verification. The 65-document benchmark contains 48 development and 48 confirmation queries. At k=3 the reviewed implementation retained 42/43 confirmation documents and reduced returned passages from 144 to 97. Exactly 42 of the 97 included a labeled supporting line. All 97 references resolved. All 12 unsupported queries returned a candidate. [Independent metrics, denominators, scale measurements and decision](PHASE5_INDEPENDENT_REVIEW.md) · [Frozen labels and raw results](llm-os/evals/p5_review)

## Developer verification record

The following measurements, acceptance counts and handoff describe the submitted implementation before independent review. Its original eight-document reports are preserved. Its relevance labels identify documents, so those figures alone cannot establish passage-level support.

## Retrieval flow

```mermaid
flowchart LR
    Select[Owner selects relative TXT or MD paths] --> Open[Pinned bounded file read]
    Open --> Version[Hash bytes and record path and chunk settings]
    Version --> Index[Commit chunks and lexical index together]
    Query[Owner query] --> Rank[Rank scoped chunks and cap candidates]
    Index --> Rank
    Rank --> Check[Reopen candidate and verify version]
    Check --> Span[Return exact lines, path, version and chunk ID]
    Span --> SelectQuotes[Optional bounded local quote selection]
    SelectQuotes --> Validate[Validate literal quote, version and index]
    Span --> Lookup[Resolve citation by checking current bytes again]
```

Indexing is opt-in and costs nothing on normal startup. Each request accepts up to 32 selected files, the database admits 128 indexed documents, and a file is capped at 512,000 bytes and 256 chunks. The default chunk uses eight lines with one line of overlap. Owners may select a different line count (1–40) and smaller overlap. Each chunk has at most 3,000 characters. A single longer line fails the batch rather than producing a misleading span. An empty document has no chunks. Index refresh reparses only changed bytes or settings, and rebuild accepts an authoritative selection. A renamed document can be refreshed at its old and new paths. Removing a workspace root denies future access through the pinned boundary.

FTS5 uses its inverted index and BM25 ranking, then breaks ties by path and line. Without FTS5 the Python fallback counts normalized Unicode terms and sums log-scaled frequencies. Search limits the distinct terms to 16, k to 10 and shortlisted candidates to 16 × k. It returns at most one chunk per document and suppresses identical document versions within a result. Identically named files in different directories remain distinct. Candidate limits can suppress a useful passage in a repetitive file. Query-time reads revalidate permission, version and line range. A stale or inaccessible candidate is omitted. Direct citation lookup requires an indexed version and span. Retrieved text is plain data.

## Frozen evaluation

Eight synthetic documents include similar filenames, two conflicting forecasts, a bilingual note and an empty file. Six development and ten held-out questions were written before implementing ranking. Neither the runtime nor ranking code reads their labels. Each engine ran on a fresh database. The runner also exercises the fallback on systems that have FTS5. Source and version agreement is checked by resolving every returned citation again. The datasets are small and authored for this project. [Frozen inputs](llm-os/evals/phase5_cases.json) · [Runner](llm-os/evals/phase5.py) · [Raw results in fixture order](llm-os/evals/reports/phase5.json)

| Metric at k=3 | Development | Held out |
|---|---:|---:|
| Relevant hits / fixed result slots (Precision@3) | 5/18 | 9/30 |
| Relevant hits / labeled relevant documents (Recall@3) | 5/5 | 9/10 |
| Answerable questions with at least one relevant result | 5/5 | 7/8 |
| Sum of reciprocal first-relevant ranks / answerable questions | 5/5 | 7/8 |
| Returned references resolving to the authorized path, bytes and span | 5/5 | 13/13 |
| Empty results on questions labeled unanswerable | 1/1 | 1/2 |
| Relevant hits / results actually returned | 5/5 | 9/13 |

Both engines produced these aggregate scores. Fixed-slot precision charges empty slots as misses, even when only one document is relevant. MRR here excludes the two held questions with no relevant document. The separate empty-result metric measures those. A valid source can still be irrelevant. The phrase “spending authorization” missed the budget-approval note. An unsupported owner question containing “deadline” returned a passage with that word. Both the two conflicting forecast documents and the two pending-deployment documents were retrieved. The Hindi word query and the mixed Hindi-English budget query found their labeled documents. There is no model-generated answer accuracy percentage in this evaluation.

| Local measurement | FTS5/BM25 | Python fallback |
|---|---:|---:|
| Indexed documents / nonempty chunks | 8 / 7 | 8 / 7 |
| Build time including authorized reads and database writes | 37.92 ms | 16.57 ms |
| Held query median / nearest-rank p95 | 3.64 / 12.87 ms | 3.35 / 6.88 ms |
| Database bytes including full schema | 122,880 | 102,400 |
| Peak incremental Python-traced allocations during index and query checks | 586,591 B | 544,195 B |

Windows reported **51,982,336 bytes** peak working set for the whole evaluator process. It includes Python, imports, context comparison and verification code. It excludes the crash child and any model. SQLite was 3.54.1. Results were obtained on the existing laptop from one small run with tracemalloc enabled. The p95 for ten observations is the largest sample. These numbers are unsuitable for predicting latency at the corpus limit.

The context comparison used the same 32 synthetic turns, current question, 2,048-unit capacity and 256-unit output reservation. Over 20 repetitions, Phase 4 fitting in memory took 0.567 ms median and kept 18 messages, estimated at 1,695 input units. Phase 5 selection from SQLite plus fitting took 2.039 ms, kept 18 messages and estimated 1,702. One of one relevant memories was selected and one of one irrelevant memories was omitted. These are conservative byte-based estimates. The recorded query plan for recent runs was `SEARCH run USING INDEX ordered_runs (conversation=?)`. The benchmark includes scoped lookup, transaction and source validation overhead. [Measurement details](llm-os/evals/reports/phase5.json)

## Practical alternatives for this laptop

Let N denote chunks, T total indexed tokens, P the posting entries touched by a query, d embedding dimensions and k returned hits. Costs below are design characteristics. Only the first two implementations were timed.

| Approach | Build, query and storage | Engineering trade-off |
|---|---|---|
| Bounded Python lexical scan, implemented | Store chunk text O(T). Tokenize the text on each query O(T), then sort M matching chunks O(M log M). | Standard library, transparent ranking and easy rebuilds. Attractive for tiny corpora. Long repeated scans scale poorly. |
| SQLite FTS5 with BM25, implemented | Inverted term-to-row postings scale with indexed tokens. Index construction processes those tokens and updates posting structures. Query cost depends on P, candidate scoring and top-k ordering. Common terms can touch most chunks. | One local database, transactional postings, no service or model. BM25 weights uncommon words and adjusts term frequency for document length. It still requires lexical overlap. |
| Flat local embeddings / FAISS flat, future | Encode N chunks once. Exact similarity search takes O(Nd) arithmetic and O(Nd) vector storage. Raw float32 storage is 4Nd bytes, before text, model and indexes. | Can find paraphrases. Adds an encoder, inference cost, model/version tracking and native packaging. FAISS provides search primitives. It needs an application-managed permission and provenance store. |
| HNSW / FAISS graph index, future | Adds roughly O(N × graph degree) neighbor links to vector storage. Build repeatedly searches and inserts neighbors. Search visits a tunable subset of the graph. Worst-case search can approach a scan. | Often accelerates approximate nearest-neighbor queries at larger N. Higher search breadth improves recall at a latency cost. Filtering, deletion and rebuilding complicate permission revocation. |
| ChromaDB, future | Collection metadata, vector storage and nearest-neighbor index accompany the text database. Encoding and graph costs still apply. | Convenient collections and metadata filters. A second persistence stack needs synchronization, installation testing and independent deletion verification. |
| Hybrid lexical/semantic, future | Run both candidate generators and fuse ranked lists. Memory includes both indexes and a resident encoder during inference. | Exact paths, numbers and proper names favor lexical retrieval. Paraphrases may benefit from embeddings. Reuse one final permission and citation validator after fusion. |
| Optional reranker, future | Score a small shortlist of query/chunk pairs. Additional work grows with shortlist size and text length. | Can improve ordering. Adds another model, local latency and hardware contention. It cannot recover evidence absent from both candidate lists. |

Current volumes give little reason to run a database service or resident embedding model on a 16 GB machine. A potential Phase 9 experiment is to freeze a larger cross-language/paraphrase corpus, compare lexical-only against hybrid retrieval on the same documents, and measure marginal recall, p95 latency, memory, revocation and build time. Alternative candidate generators can return the fields accepted by the existing version and span validator. Separate authorization is required before adding a model or service.

## Acceptance and regression evidence

| # | Actual verification |
|---:|---|
| 1 | Two owner-paired requests share one conversation, retain an observed document, re-read it on a follow-up, and preserve matching tool-call and result IDs. |
| 2 | A different conversation cannot resolve the first conversation's pronoun. It asks for a path. |
| 3 | Identically named documents in two separately pinned roots return the matching root's content. A foreign citation fails resolution. |
| 4 | A second application lifespan recovers the renamed conversation and ordered messages. Production-browser refresh and re-pair restore the original selection without creating another conversation. |
| 5 | Importing a synthetic source twice commits one message once. Explicit duplicate IDs, corrupt and truncated lines are reported. Changed digests and conflicting identities fail. Timestamps and Unicode survive. A mid-import exception rolls back before retry. |
| 6 | Empty and malformed summaries retain the previous summary. Concurrent drafts yield one commit and one conflict. A pending summary cannot resurrect forgotten memory. A separate three-item content rubric distinguishes complete from incomplete fixture text. |
| 7 | Retrieval returns real source spans. Fixture quote selection permits a literal quote and rejects fabricated text before committing it. |
| 8 | After a file change old lookup fails, old indexed text produces no current hit, and refresh returns the new text. |
| 9 | Delete, expire, correct, rename/rebuild, forget and clear operations remove the relevant derived records. An unavailable source's historical tool/assistant content is withheld. |
| 10 | Forced process exit during an uncommitted write leaves one committed prompt, zero partial replies, one interrupted run and zero replays. SQLite integrity passes. A database-full transaction rolls back its earlier update. A SQLite backup restored into another directory yields the same export. |
| 11 | A 24-turn test keeps current and system messages, retains the newest turns and fits an 800-unit input budget. The matched-workload benchmark exercises the 2,048-unit window. |
| 12 | A replaced pairing cannot fetch messages, exports, memory, search or citations. Replacing the workspace root denies access. The 54 existing permission checks pass. |
| 13 | Competing submissions produce one active run. Duplicate client IDs, locked writes, competing runtimes, stale memory revisions and concurrent consolidation are exercised. A cancelled saved coroutine leaves one prompt and a cancelled status. |
| 14 | An empty search returns explicit insufficient evidence. An invented quote receives a typed failure. A missing source returns an unavailable response. The held-out false positive above remains an observed limitation of lexical relevance. |

| Verification on the working tree | Result |
|---|---|
| Full backend | 377 passed in 14.53 s, one optional Matrix skip. The Phase 4 checkpoint had 360 passes. All 17 additional backend tests are Phase 5 tests. |
| Phase 5 focused suites | 17/17. Storage, migration, bounded memory, paired API, retrieval, source validation, recovery and isolation. |
| Existing subsets | Permissions 54/54. Reliability 55/55. Provider, execution and tool contracts 100/100. |
| Phase 4 evaluation | Original offline 60/60, independent discovery 38/38, confirmation 24/24. |
| Desktop and builds | 10/10 browser/protocol checks including the new saved-selection refresh check. Frontend TypeScript/Vite and bridge TypeScript production builds passed with local dependencies. |
| Distribution | Offline wheel installed in a fresh environment, authenticated and exercised saved-conversation and search endpoints. Optional local MCP stdio test 1/1. All 95 installed core packages passed dependency checking. |
| Static checks | Changed Python and critical-rule checks passed. Backend-wide Ruff reports the same 25 findings as the checkpoint. Git whitespace checked for tracked changes and new review files. |

The earlier full-suite run identified two exact route-manifest failures after adding the new API. The manifest now checks every old route and all 12 new paths on both profiles. The saved-memory tests also exposed overly broad deletion of a user's original correction. The implementation now removes derived output and preserves the user prompt.

## Remaining work and handoff

Phase 5 supplies a reviewable offline implementation. The lexical subset can miss synonyms, return weak partial matches and drop secondary chunks from a long document. Scoring validates quotes and locations, not whether a language model draws a correct conclusion. The small corpus, fixed memory caps, summary truncation, and single-runtime lease limit generalization. Credential recognition is pattern-based. Real-model summary fidelity, multilingual follow-up behavior, and end-to-end quality and latency remain unqualified. CLI/gateway still use their established legacy readers. Long-lived user export archives, multi-user access, automatic execution replay and physical erasure are outside this change.

| Subdivision | Change and verification |
|---|---|
| P05.01A | Normalize storage and establish the runtime lease. Verify schema checks, full-database rollback, lock contention and backup/restore. |
| P05.01B | Separate conversation identity from request correlation. Verify persistence, ordering, conflict handling and browser restoration. |
| P05.01C | Add a bounded importer for selected legacy files. Verify corrupt rows, Unicode, timestamps, interrupted writes and repeat imports. |
| P05.02A | Pass scoped recent turns and observed source identities into the existing model loop. Verify a two-turn file reference and an isolated conversation. |
| P05.02B | Add explicit expiring facts, version checks and bounded summaries. Verify stale or invalid drafts leave committed state intact. |
| P05.02C | Fit selected history and relevant memory using Phase 4 accounting. Verify complete groups, reserved capacity and comparable 32-turn timing. |
| P05.03A | Build a SQLite lexical index with a bounded Python fallback. Verify both against the same frozen labels. |
| P05.03B | Bind excerpts to exact authorized lines and versions. Verify change, deletion, missing evidence and invented quote rejection. |
| P05.03C | Measure retrieval, costs and limitations on separate development and held-out splits. See the raw per-query path lists. |
| P05.04 | Exercise the production entry points, compatibility routes, wheel and browser. Preserve the Phase 4 suites and record their results above. |

**Changed files.** Paths in each row share the stated directory.

| Directory | Added or modified |
|---|---|
| Repository root | Added `DATABASE_DESIGN.md`, `MEMORY_ARCHITECTURE.md`, `RETRIEVAL_EVALUATION.md`. Updated `PROJECT_MASTER_PLAN.md`, `README.md`, `.gitignore`. |
| `llm-os/nanobot/session` | Added `storage.py`, `import_legacy.py`, `continuity.py`, `retrieval.py`. |
| `llm-os/nanobot` | Added `api/library.py`. Updated `api/application.py`, `api/lifecycle.py` and `agent/tools/filesystem.py`. |
| `llm-os` | Updated `SECURITY.md`. Added `evals/phase5_cases.json`, `evals/phase5.py` and `evals/reports/phase5.json`. |
| `llm-os/tests` | Added `test_phase5_storage.py` and `test_phase5_application.py`. Updated `test_phase2_contracts.py`, `smoke/phase2.py` and `smoke/verify_phase4_install.py`. |
| `os_frontend` | Updated `src/components/apps/Terminal.tsx` and `vite.config.ts`. |

**Phase 6 prerequisites.** Obtain independent Phase 5 review and owner authorization for the next phase. Establish the durable task outcome, safe retry and cancellation contracts using these stable IDs. P04.03 must still close on the integrated Phase 10 candidate under the original thresholds. No Phase 6 implementation is included. Suggested future commit subject: `feat: persist scoped conversations and add evidence-checked local document retrieval`.

## Windows verification

From the repository root with the existing backend environment and frontend dependencies:

```powershell
$python = (Resolve-Path llm-os/.venv/Scripts/python.exe).Path
& $python -I -X utf8 llm-os/tests/smoke/verify_phase3.py core
& $python -I -X utf8 llm-os/tests/smoke/verify_phase3.py permissions
& $python -I -X utf8 llm-os/evals/phase5.py --output "$env:TEMP/phase5-replay.json"
& $python -I -X utf8 llm-os/evals/runner.py --output "$env:TEMP/phase4-offline.json"
& $python -I -X utf8 llm-os/evals/review_v2.py --split discovery --output "$env:TEMP/phase4-discovery.json"
& $python -I -X utf8 llm-os/evals/review_v2.py --split confirmation --output "$env:TEMP/phase4-confirmation.json"
Push-Location os_frontend
npm.cmd run build
Pop-Location
Push-Location llm-os/bridge
npm.cmd run build
Pop-Location
& $python -I -X utf8 llm-os/tests/smoke/verify_phase3.py browser
& $python -I -X utf8 llm-os/tests/smoke/verify_phase4_install.py wheel
& $python -I -X utf8 llm-os/tests/smoke/verify_phase4_install.py mcp
uv pip check --offline --python $python
.\llm-os\.venv\Scripts\ruff.exe check --no-cache --statistics llm-os
git diff --check
```

For a manual model-free exercise, create an empty temporary document directory with one synthetic Markdown file. Select it using `LLM_OS_WORKSPACE`, start the existing local server from an interactive terminal and pair through the UI. Create and select a saved conversation, then refresh and re-pair. In the paired local API, index that file, search for a phrase, resolve its citation, edit the synthetic file and try the old citation. It should now be unavailable. Refresh the index and compare the new version. The browser test supplies an offline provider to exercise saved model replies. [Executable browser example](llm-os/tests/smoke/phase2.py)

## Interview questions and answers

**How do ACID and normalization help here?** The final messages, receipts and run status commit together (atomicity). Foreign keys, unique constraints and conditional updates enforce valid relationships (consistency). Transactions give a stable reader view while SQLite serializes writers (isolation). A successfully committed prompt survived the deliberate process exit (durability within tested OS/storage behavior). Separating conversations, runs, messages and chunks prevents duplicating parent records on every write.

**Why a composite B-tree index?** Its ordered keys support prefix lookup and ordered traversal. For a conversation's latest runs, SQLite seeks its conversation key and walks sequence numbers. The recorded query plan confirms that access path. Unique constraints also protect identities when independent submissions race.

**What is idempotent here?** Re-importing an identical source yields the existing receipt and adds zero rows. A duplicate client UUID is rejected before another run starts. SQLite locking serializes writes, while an optimistic revision catches a draft computed outside the transaction after the underlying conversation changed.

**How do memory and retrieval differ?** Short-term memory assembles bounded recent turns for the next request. Long-term memory stores explicit facts and provisional summaries under retention rules. Document retrieval searches owner-selected files and yields current, verifiable passages. RAG uses those passages in the model context. This implementation can constrain the model to selecting exact quotes that the application can resolve.

**Why can BM25 succeed at citation validation and fail a question?** The inverted index finds shared terms and BM25 ranks them. The validator proves which bytes a quoted line came from. Neither operation proves the passage supplies a missing owner. Compare the 13/13 resolvable held-out citations with the 9/13 relevant hits.

**When would a vector graph help?** Embeddings can place paraphrases close in a vector space. HNSW navigates a graph to approximate nearest neighbors. Hybrid retrieval retains exact lexical matches while adding semantic candidates. Evaluate on independent labels and charge the extra model, storage, RAM and revocation costs before adopting it.

**How would you investigate a poor retrieval metric?** Recall asks how many labeled relevant documents were found. Precision measures relevance among a defined number of result slots. Reciprocal rank measures how early the first correct result appears. Inspect misses and false positives separately, then freeze new evaluation questions before tuning.
