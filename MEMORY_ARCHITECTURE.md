# Conversation memory and retrieval

Grounded saved turns assess the current question’s requested facts against authorized, versioned passages. The run retains its factual assessment with its answer. Replaying the client identity reads the committed result, including multiple passage references for one file. Source invalidation also invalidates its current assessment. Conversation context still uses the existing bounded construction, expiry and revocation rules. [Phase 6.1 grounding and limits](PHASE61_GROUNDING.md)

## Before Phase 5

```mermaid
flowchart LR
    Terminal[Terminal React state] --> Execute[POST /execute]
    Execute --> Key[New request ID and session key]
    Key --> Bus[Message bus and agent]
    Bus --> Session[Transient HTTP session]
    Session --> Fit[Phase 4 complete-turn context budgeting]
    Fit --> Model[Provider and scoped tools]
    Model --> Terminal
    CLI[CLI and gateway] --> JSONL[JSONL session files]
    JSONL --> Cursor[Consolidation cursor]
    Cursor --> Markdown[MEMORY.md and HISTORY.md]
```

The prior HTTP adapter correlated each reply using a fresh request ID embedded in its chat key. Terminal generated a component-local user ID. HTTP sessions were transient, so refresh and restart discarded continuity. CLI and gateway used the channel/chat session key to load and rewrite JSONL. The session held the last consolidation offset. The old consolidator sent unconsolidated messages to the model, validated a virtual tool call, appended history and rewrote memory in separate filesystem operations. An in-process lock serialized some work within a session. Different sessions could update the same Markdown files. A crash between those writes and saving the cursor could lose or duplicate an update.

The agent assembled a system message, recent turns with assistant tool calls and tool observations, and a current user message. Phase 4 reserved output capacity and dropped whole old user turns until model-token or conservative UTF-8 accounting fit. It retained a request-local read/list evidence map and transient usage counters. I09 concerns identity, I13 privacy, I14 atomic state and I23 bounded context and measurement.

## Design decision

Persistent conversations are an explicit owner operation. Stable identity and SQLite history belong to the saved conversation. The existing one-shot transport and its limits remain available. Store application data outside the selected document directory, bind it to the OS owner and pinned workspace identity, and keep independent conversation and run IDs. Use short SQLite transactions around state changes, off the asynchronous event loop. File permissions and current source versions are checked when evidence is used. Search begins with bounded lexical retrieval on the existing laptop. The frozen corpus lives in [phase5_cases.json](llm-os/evals/phase5_cases.json).
## Saved conversation flow

```mermaid
flowchart TD
    Pair[Paired owner and pinned workspace] --> Select[Select saved conversation]
    Select --> Begin[Commit prompt with unique run ID]
    Begin --> Recent[Load bounded recent completed turns]
    Recent --> Bind[Resolve follow-up or ask which source]
    Bind --> Pick[Select matching reviewed memory or summary]
    Pick --> Fit[Reserve output and fit complete turns]
    Fit --> Agent[Bounded Phase 4 agent and read-only tools]
    Agent --> Finish[Validate revision and current evidence]
    Finish --> Commit[Commit messages, receipts, usage and terminal state]
    Commit --> UI[Display answer and restore historical messages on refresh]
```

The Terminal starts in temporary mode. **New saved conversation** asks for a title. Selection is explicit and stays in that tab's session storage. Refresh requires pairing again and loads up to 100 recent messages. The bearer stays in application memory. A new tab can select the same conversation through the owner API. The default desktop command and `POST /execute` retain one-shot semantics. Durable history across server restarts requires selecting the same persistent workspace. Saved-turn inference uses the local HTTP profile. Configured-provider and gateway workloads keep their previous execution paths.

### Context and memory lifecycle

1. Commit the current prompt and create the run. Read at most 16 eligible completed turns in deterministic order. Failed, interrupted and invalidated outputs are excluded. Load the same conversation's unexpired memories. Unreviewed imports are excluded from model context.
2. For supported follow-ups such as “summarize that”, check the most recent source-bearing turn among six recent turns in the past 24 hours. Reuse one unambiguous relative path. Ask for clarification if it contains multiple possible documents or lacks an eligible source. An unavailable source produces an explicit message. Explicit filenames use the normal Phase 4 route. Negation and examples suppress implicit binding. This is a bounded lexical heuristic for document references.
3. Retain complete assistant call/tool observation groups only for a relevant, previously read source whose bytes still match. A follow-up must obtain a fresh read to answer about that file. Tool output never authorizes a new tool. Current action selection and authorization still go through the Phase 4 registry.
4. Match query words against reviewed facts, project notes and provisional summaries. Add up to four entries as labeled historical data, after ordinary history so they survive trimming longer. Equal memory bodies are deduplicated. Owners create or correct durable facts explicitly. Updating a record requires its current revision. There is a 128-record cap per conversation for new explicit entries.
5. Build the normal local system prompt and preserve the current request. Reserve the configured output limit, include only offered schemas, then discard oldest whole user-turn groups until the provider token estimate or conservative UTF-8 bound fits. Essential inputs that exceed the budget fail explicitly. Explicit quote selection also drops the lowest ranked candidate when the evidence cannot fit. No fixed percentage of the context is reserved for memory.
6. Commit sources, usage and assistant/tool messages with a revision check. Metrics include candidate memory counts, selected chunks, context construction time, token-count method, reserved tokens and provider-reported usage when available. Synthetic providers that report no usage leave actual tokens unknown. Selection counts precede final context trimming.

| Kind | Controls and retention |
|---|---|
| Transcript | Explicit saved conversation, one run per prompt. Owner can page, export, rename and delete. Tool proposal and result IDs retain their association. Export labels the transcript historical. |
| Fact/project note | Owner-created or explicitly reviewed. Optional absolute expiry. Revision prevents lost updates. On correction, expiry or forgetting, invalidate summaries and remove derived assistant/tool output from memory-dependent runs. Preserve the owner's original prompts. This conservative dependency policy can remove extra derived answers. |
| Summary | Owner requests consolidation. Up to 12 committed user prompts contribute up to 500 characters apiece plus the previous summary. A bounded local provider returns a validated JSON string field. One atomic update advances the cursor and version. A repeat with no new input performs no inference. Original messages remain available even when a late correction lies beyond the summary input cap. |
| Document evidence | Owner-selected indexing stores chunks and versions. Direct tool reads produce independent path/version receipts. Only current authorized excerpts can issue or resolve a retrieval citation. Ordinary transcripts remain historical and source-dependent output is filtered if source access disappears. |
| Temporary state | Pending calls, active owner token, approvals and audit correlation stay in the running process. Browser session storage holds only selection. A saved conversation cannot restore an old approval. |

A summary remains model-authored and unreviewed. The independent content rubric in the tests checks a corrected location, an instruction and an unresolved assignment. The scripted complete summary scored 3/3 and a deliberately obsolete, incomplete candidate scored 1/3. This checks the rubric's sensitivity. Fidelity of summaries written by an actual local model remains unmeasured.

### Independent review corrections

A persisted per-conversation cutoff applies to **both** model context and summary input. Forgetting, correction, expiry and removal of a document with dependent runs invalidate derived outputs and advance this cutoff. Earlier owner-authored prompts remain accessible through transcript and export. They cannot silently recreate a forgotten assertion in a new summary. This conservative choice can omit unrelated older discussion from automatic context. Independently approved, unexpired facts remain eligible. Explicit new messages can introduce information again.

Document follow-ups recognize indirect references such as “does it mention” and “those tasks”. A short interrogative can also bind through a substantive word shared with the prior tool observation. The existing six-turn, one-day limit, ambiguity handling, change-of-subject, negation, current permission and version checks still apply. This rule can miss a paraphrase with no shared vocabulary. Browser tests exercised two tabs, selection changes, same-origin server restart and continued a saved conversation. Switching to a different workspace clears an unavailable selection and displays the reason. [Evidence and remaining limitations](PHASE5_INDEPENDENT_REVIEW.md)

### Paired application operations

All paths below are relative to `/library`. The existing loopback, bearer, trusted-origin and request-size controls apply. Search and indexing use the pinned workspace boundary. Error bodies are sanitized. The following operations are available through the local API.

| Operation | Method and path |
|---|---|
| Create/list/get/rename/delete | POST or GET `/conversations`, GET/PATCH/DELETE `/conversations/{id}` |
| Continue and restore | POST `/conversations/{id}/turns` with prompt and optional client UUID, GET `/conversations/{id}/messages?after=0&limit=50`. A latest-page option serves the Terminal. |
| Review/export | GET `/conversations/{id}/export`, GET/POST `/conversations/{id}/memory`, PATCH/DELETE `/conversations/{id}/memory/{mid}` |
| Consolidate | POST `/conversations/{id}/consolidate` |
| Index/search | POST `/documents/index` with relative paths and optional rebuild/chunk settings, POST `/documents/search` with query and k |
| Verify/forget | GET `/documents/citation?reference=…`, DELETE `/documents/index?path=…`, DELETE `/history` for the current workspace |

A turn with `search_query` returns matching passages. Optional `evidence_mode="select_quotes"` sends bounded labeled candidates and conversation context through the local provider with no available tools. The application accepts only a candidate index and a literal quote present in that candidate. It constructs the reference and rechecks the file and index before saving. A malformed or invented quote fails the turn. Empty selection returns insufficient evidence. A valid quotation can still be irrelevant to the question. Files and Memory Manager now expose these authenticated operations in the desktop. See the Phase 7.07 controls below.

### Deletion and maintenance

Deleting a conversation cascades to its runs, messages, citations, summaries, explicit facts and import receipts. The document index is an independent workspace selection and survives conversation deletion. Removing a document deletes its chunks and index postings, derived tool/assistant messages and receipts in affected runs, and their conversations' summaries. Original user prompts survive. A scoped history clear removes both trees. Expiry is enforced when the affected conversation is accessed. Backups and previously exported copies have independent lifetimes. Free text secret screening recognizes common credential assignments, headers, key formats and credential-bearing URLs. Arbitrary unlabeled secrets cannot be reliably identified from text. Keep secrets outside saved prompts and selected documents.

The existing CLI/gateway JSONL and Markdown consolidation interfaces remain available. This implementation introduces an explicit offline import and retains the old readers for rollback. Unifying every channel's retention and consent policy is separate work. [Storage and recovery](DATABASE_DESIGN.md) · [Retrieval and verification](RETRIEVAL_EVALUATION.md)

## Phase 7.07 owner controls

Memory Manager shows one saved conversation at a time. The list exposes the existing four categories, provenance, review state, revision, lifetime and owning conversation. A user can review one of their own Assistant messages, edit the proposed text and explicitly save it. The message pointer identifies the originating turn. Where that turn used documents, opening its evidence applies the current authorization and citation checks. A reviewed note has its own lifetime. Model answers, indexed passages and transcript messages do not automatically become approved preferences.

The owner can explicitly link a reviewed fact or project note to a second saved conversation. The reference follows the canonical record and is visible in the destination's Linked filter. A new conversation starts without links. Correction, expiry, forgetting or removal of the source conversation advances the context cutoff and invalidates dependent outputs and summaries in affected chats. Removing a link applies that cleanup to the destination alone. Requests already generating must pass the revision and expiry checks before committing. The four-record context-selection limit and final prompt budget still apply.

Case-folded duplicate text and duplicate owner-defined subjects are rejected within an authorized scope. Subjects let a user identify two values as competing facts. Different free-text statements without a common subject can coexist. A stale form retains the proposed edit and displays the current revision for explicit reconciliation.

Expiry is logical removal on access. There is no retained expired-text catalog. Original user messages, independent documents, backups and earlier exports have separate lifetimes. The consolidation cutoff prevents old inputs from recreating a removed note. Existing legacy-import receipts prevent reprocessing an unchanged import while the receipt exists. The feature does not promise physical erasure or recognition of every unlabeled secret. [Workflow evidence and limits](docs/ui-audit/phase-7.07/README.md)

## Complete-turn budget fitting

When the optional model counter gives no usable count, the inference fitter computes the compact UTF-8 request size and the established per-message allowance. If older complete turns must be dropped, it subtracts their exact serialized contribution from the previous fallback estimate. Model-specific counters retain priority on every window. The selected messages, tools, evidence, output reserve and context failure boundary remain the same. [Cost and boundary measurements](docs/performance/phase-8.09/README.md)

## Independent context parity

The integrated review compares complete messages, tool-call identifiers, result ordering, count method and capacity disposition. Thirty additional budget/history cases include an empty conversation and an oversized multilingual user instruction. The captured synthetic provider trace separately measures UTF-8 request size and attempts. Provider billing and answer quality under live inference retain their Phase 10 gate. [Parity](docs/performance/phase-8.10/edges.json) · [Request profile](docs/performance/phase-8.10/context.json)
