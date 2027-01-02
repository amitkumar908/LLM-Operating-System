# Phase 8.08 · Indexing and retrieval

Frozen before production changes.

1. Profile workspace checks, parsing, FTS operations, commit and search separately.
2. Benchmark 10, 100, 500 and 1,000 documents under production caps.
3. Measure full build, unchanged reselection, one changed file and explicit rebuild.
4. Investigate duplicate processing and independently compare a bounded candidate.
5. Preserve citation IDs, ordering, source versions, deletion and workspace isolation.
6. Check event-loop latency and transaction behavior.
7. Reproduce frozen retrieval, ranking and grounding outcomes.
8. Document decision, costs, tests, limitations and reproduction.

**8/8 verified.** Items 1–3 use the original and final scale/SQL profiles. Item 4 uses the raw alternating comparisons, independently reset update pairs and boundary parity. Items 5–7 use complete frozen rankings, fallback, stale-source and deletion assertions, original grounding, loop tails and the 36 persistence, 45 grounding and 4 Files tests. Item 8 retains only reduced construction of chunk strings. [Report](README.md) · [Parity](parity.json) · [Regression](targeted.json)
