# Phase 7.06 · File Explorer and document intelligence

27 December 2026 · Windows · production frontend in installed Chrome · loopback API · disposable synthetic workspaces

All 40 requested workflows passed. Files now carries a selected document from its directory entry through indexing, a saved Assistant run and a verified return to the cited lines. Opening a changed source displays an error and clears the highlight. Live-model quality remains a separate Phase 10 release requirement.

## Audit and implementation

| Starting point | What the audit found | Delivered behavior |
|---|---|---|
| Already working | Pairing, the workspace permission boundary, relative paths, small-directory listings, inert downloads, SQLite indexing, source lookup, saved runs, window identity and rehearsal approvals | Reused the same API client, permission decisions, SQLite store, local execution service, Markdown renderer and desktop window store. |
| Partially implemented | Files could open a folder or a small file. Citations opened the path without carrying the version or lines. Directory listing failed beyond 256 entries. | Paged the desktop listing, added parent/breadcrumb/history navigation, restore, selected rows, keyboard and context actions, bounded previews, and citation-aware source navigation. |
| Backend available with frontend missing | The index could refresh, remove and search selected documents. | Added explicit index management, live version checks, unchanged-refresh feedback, failure feedback, confirmed removal and separate filename and indexed-content searches. |
| Missing and required | No bounded recursive filename search, cited preview contract or explicit two-document scope. | Extended the existing endpoints. The two selected relative paths are part of run identity. Each document supplies independent evidence. |
| Outside scope | Arbitrary writes to personal workspaces, new search engines, binary viewers and live inference | Real workspaces keep their read-only file controls. Create, edit and rename use the existing synthetic rehearsal and approval flow. |

## Supported behavior and boundaries

- **Navigation and search.** The primary Files view and floating file windows share the explorer. Back and Forward restore directory, query, filter, selection and page in that window. Filename search is case-insensitive and searches the current folder or the workspace. Debouncing, abort signals and response guards prevent older queries from replacing newer results. Pages display up to 50 rows. Sorting uses authorized metadata without reading file contents. A scan examines up to 2,048 entries in 64 directories. Search explicitly reports partial coverage.
- **Preview.** UTF-8 TXT, Markdown, JSON, YAML, TOML, logs, TypeScript, JavaScript, Python, shell, HTML, CSS, CFG, INI and backend-recognized text MIME types can be opened as text. Markdown also has a safe rendered view. Preview controls include line numbers, wrapping, selected-text copy and literal find with previous/next. Ordinary reads show up to 64 KiB and 400 lines. Binary, unavailable or unsupported content receives an explanation.
- **Indexing.** Only explicitly selected TXT and Markdown files up to 512,000 bytes are candidates. Existing content, privacy and chunk checks apply. The Files list reports membership. Manage workspace index checks up to eight files per page and reports current, outdated or unavailable. An unchanged refresh preserves the index. Confirmed removal purges dependent saved answers and evidence and invalidates their memory under the existing retention policy. The original file stays on disk.
- **Assistant.** Ask, extractive summary and comparison prepare an inspectable draft in the saved Assistant. Explicit submission uses the existing run service. Summary selects up to three representative indexed passages. Comparison retrieves up to one candidate per selected document, validates literal quotes and keeps separate paths and citations. For named facts, each source must support the requested subject. A missing side produces a partial result. General comparisons present source passages for the reader. No background indexing or automatic AI submission occurs.
- **Citations.** The evidence inspector passes the citation identity, path and originating conversation to Files. The backend verifies the digest of the same bytes it displays before returning an inclusive line range. The preview scrolls to and highlights those lines. Return to conversation restores the originating saved chat. Replacement, removal or loss of authorization can make a historical source unavailable.

## Running-application acceptance

Each number refers to the corresponding workflow in the authorization. Four integration tests exercise the production bundle and real local APIs. Only model responses are deterministic fixtures.

| Workflows | Observable evidence |
|---|---|
| 1–7 · Open, root, nested folders, breadcrumbs, history, refresh and empty folders | Opened Files, descended two levels, returned via breadcrumb, navigated Back/Forward, refreshed a newly created fixture and displayed the empty-folder state. |
| 8–11 · Name, size, modification time, filter and filename search | Verified opposite sort directions, known byte sizes and a deliberately older timestamp. Filtered supported documents and folders. Workspace filename search returned three identical basenames with distinct relative paths. |
| 12–16 · Content search, search result, text, safe Markdown and Unicode | Observed the empty index, indexed three files, searched their contents and opened a verified result and its containing folder. Text preview showed literal content. Markdown rendered a heading and kept embedded HTML inert. Opened a Hindi filename containing spaces. |
| 17–19 · Large, unsupported and missing files | A large text file displayed 400 lines with a partial-preview notice. A binary file showed its unsupported state. Deleting a file after listing produced an unavailable-resource alert. |
| 20–23 · Index, refresh, duplicate prevention and removal | Confirmed initial index, unchanged refresh, outdated status after editing, successful refresh, and confirmed removal. Read the original fixture afterward. Backend checks verified unchanged refresh returned zero changes and a renamed file became unavailable. |
| 24–26 · Ask, summarize and scope | Opened the existing saved conversation with the selected file. Explicit Send yielded its deadline. Summary prepared an editable draft and returned a labeled extractive answer. |
| 27–30 · Citation inspection, lines, staleness and return | Opened the supporting range, read the deadline in the highlighted lines, returned to the same conversation ID, then changed the file and observed HTTP 409 with no highlight. An API regression also verified the excerpt around line 411 byte-for-byte after UTF-8 decoding. |
| 31–34 · Isolation, keyboard, narrow layout and approvals | Replaced the backend at the same origin and paired with the new workspace. Used arrows, Enter, Shift+F10 and Escape. At 360 px the file remained operable without horizontal page overflow. Approved a synthetic create and rejected a rename. |
| 35–38 · Windows, switching workspaces during search, execution identity and long paths | Minimized and reopened the same file window with one identity. Replacement cleared the previous workspace query. Three explicit sends generated three submissions. The long nested Hindi filename remained accessible via its full relative path. |
| 39–40 · Comparison and reconnection | Two reports with identical basenames returned separate citations. A third document with a different deadline never reached the selector. An interrupted connection displayed an error and Refresh recovered the list. A deliberately delayed search could not overwrite newer results. |

[Browser workflows](../../../llm-os/tests/smoke/phase706.py) · [API, file-boundary, grounding and replay tests](../../../llm-os/tests/test_phase706_files.py)

## Resource measurements

Three samples per size on the local Windows machine. Values are medians in milliseconds. API times include loopback transport and response decoding. Folder-open time includes the browser click, wait for the visible rows and two animation frames. The fixture indexed one short sample per folder. Content-search times therefore characterize this small index.

| Files | Listing | Filename search | Preview | Indexed search | Changed index | Unchanged index | Open to paint | Rows shown |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 8.6 | 7.0 | 10.5 | 7.0 | 16.0 | 8.0 | 79.3 | 10 |
| 100 | 18.5 | 11.2 | 6.6 | 7.1 | 10.7 | 7.7 | 73.7 | 50 |
| 500 | 61.4 | 26.5 | 7.1 | 6.9 | 10.9 | 8.0 | 120.1 | 50 |
| 1,000 | 107.5 | 43.8 | 6.5 | 6.8 | 15.4 | 7.4 | 161.6 | 50 |

Each of the 12 folder opens issued one workspace listing request. Second-page checks verified the first entry beyond row 50. Backend and benchmark harness shared a Python process whose sampled working set ranged from 79.4 to 84.4 MiB. Renderer JavaScript heap snapshots ranged from 5.2 to 9.0 MiB. These snapshots exclude other Chrome processes, GPU memory and peak allocations. File count still affects metadata scan and sort time even when only 50 rows render. [Raw measurements](performance.json) · [Reproducible sampler](measure.py)

## Regression verification

| Check | Result |
|---|---|
| Complete backend | 481 passed, one existing optional Matrix skip. Includes three new Files regression tests. |
| Permission and database suites, separately repeated | 54/54 permission checks and 36/36 Phase 5 storage, retrieval and application checks. |
| Desktop | 4/4 Files browser groups covering 40 workflows, 6/6 Assistant groups covering its 30 workflows, 13/13 browser/protocol tests, 22/22 shell workflows across eight sizes and 7/7 window tests. |
| Frozen offline AI and grounding | 60/60 original offline AI, 38/38 and 24/24 routing. Historical grounding 57/60, source-bound regression 58/60, confirmation 43/44 and 27/27. |
| Build and static analysis | TypeScript, Vite production bundle, changed-Python Ruff checks and Git whitespace checks passed. |

To reproduce, build the production frontend and run its `test:windows` script. Use the project interpreter with `llm-os/tests/smoke/verify_phase3.py` and suites `files`, `core`, `assistant`, `browser`, `permissions` and `phase5`. Run the P07.03.1 verifier with `--workflows-only`, then run the performance sampler. [Frozen evaluation commands](../../../PHASE6_ACCEPTANCE.md#reproduction)

## Remaining limits and next gate

Bounded recursive search can omit matches beyond its budget. Open a narrower directory and use current-folder search there. Preview find covers only displayed lines. Index content search returns up to ten current passages, and reports no relevant current passage if the index exists but all results are stale or irrelevant. Summaries are extractive. Comparison supports two documents and can miss relevant passages. The independent grounding results still include documented misses. Navigation history and selection last for the mounted view in its paired session.

P07.07 requires separate owner authorization. Its prerequisites are the verified conversation identity and owner-scoped SQLite memory APIs, provenance and expiry fields, version-checked edits and deletion, and the existing invalidate-on-source-removal behavior. Its acceptance should cover switching conversations, stale edits, expiry, deletion and accessible recovery. P04.03 remains mandatory at P10.02 under the original live-model thresholds.
