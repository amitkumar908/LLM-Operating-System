# Phase 6 desktop API

A saved synchronous caller that attaches to an existing run can disconnect independently. Disconnecting the synchronous caller that created a saved run requests cancellation and waits for cleanup. A saved Terminal that loses the submission response looks up its client UUID. Once that lookup confirms acceptance, a deliberate repeat gets a fresh UUID. The current-source view also checks that the original cited line span can still be opened. [Independent API verification](PHASE6_INDEPENDENT_REVIEW.md)

Pair against the loopback server. Send the in-memory bearer token on protected requests and a trusted loopback Origin on mutations. Workspace and owner scope come from the paired server and its leased database. A user label in a request carries no authority. Generated OpenAPI describes the model fields and validation bounds.

| Method and path | Contract |
|---|---|
| POST `/library/conversations` | Supply a title. An optional client UUID makes retries of the same create request return the same conversation. A different title with an occupied UUID returns 409. |
| GET `/library/conversations/{cid}/messages` | Use `latest=true` for the tail, then `before=<oldest message ID>` for the preceding page. Both return chronological rows and apply the existing retention and access filters. Add `run_id` to page public user and assistant messages for one run. A mismatched conversation returns 404. Tool calls and tool results are excluded from this view. |
| GET `/library/conversations/{cid}/export?transcript_only=true` | Returns the title, historical flag and public user/assistant text from one snapshot. The existing full owner archive remains available at the same URL without the option. |
| POST `/conversations/{cid}/runs` | Supply a client UUID, prompt of 1–16,000 characters and optional search query up to 512 characters. When searching, an optional relative TXT/Markdown `document` scopes candidate selection and participates in request identity. New or active work returns 202 and Location. Equivalent terminal replay returns 200. |
| GET `/runs/{rid}` | State, conversation, client ID, timing, provider/model, sanitized failure, usage, available current response and versioned citations. Optional `conversation` scopes the lookup and returns 404 on a mismatch. |
| GET `/conversations/{cid}/runs` | Summaries include the admission time in `created` (Unix seconds). Use `after` for later sequence numbers, `latest=true` for descending order and exclusive `before` for older rows. `limit` accepts 1 to 100. A `client_id` lookup resolves an accepted submission within this conversation. |
| GET `/runs/{rid}/events` | Ordered JSON pages of up to 100 records with sequence, run ID, kind and Unix timestamp. Use `after` to resume. |
| POST `/runs/{rid}/cancel` | Returns current state. Active work can first return cancelling. Repeat safely or poll for cleanup. |
| POST `/actions` | Create/edit/rename require rehearsal policy. Optional `origin` binds the file approval to an existing saved conversation and participates in request identity. Supply a UUID Idempotency-Key header for retry-safe preview creation. Returns run ID, receipt, expiry, original and proposed text, operation and diff. Terminal replay returns run and status. |
| GET `/runs/{rid}/approval` | Read an existing file, connector or cloud preview in the owning session. The service validates the workspace, policy and bound resource version. The full proposal includes byte counts, requested and expiry times, and a source content digest when applicable. |
| GET `/permissions` | Current capability decisions, session-valid pending count and pending external requests. Only explicitly opening a preview retrieves a decision receipt. |
| GET `/task-history` | Paired workspace summary, newest first. `approvals=true` selects recorded rehearsal approvals. Filters include exact `run_id`, `conversation`, execution `status`, approval `decision`, `operation`, substring `q` (title, run ID or target), inclusive `since` and exclusive `until` in Unix seconds. Use `sort=newest` (default) and the exclusive `before` sequence for descending pages, or `sort=oldest` and the exclusive `after` sequence for ascending pages. `limit` accepts 1–100. Returns `items` and `more`. Private one-shot API receipts and transcript bodies are excluded. |
| POST `/actions/{rid}/{choice}` | Send the receipt with choice `approve`, `reject` or `cancel`. A changed preview or repeated confirmation returns conflict. |
| GET `/library/documents/index` | Read the workspace index count. Individual source versions are checked during retrieval and citation inspection. |
| POST `/library/documents/index` | Explicitly select authorized relative paths. `indexed_paths` confirms which submitted files were indexed or already current. An absent or ineligible selection is omitted. |
| GET `/library/documents/citation?reference=…` | Resolve the document version and line range against current authorized bytes. An unavailable version returns 404. |

## Command palette search

The paired desktop sends `POST /library/palette-search` after a search pause. Its JSON body accepts `term` (up to 128 characters), `scope` (All, Files, Documents, Conversations, Memory, Tasks or Approvals) and an optional selected `conversation` ID. Mutations and this read-only POST share the existing trusted-origin and bearer checks. The search term travels in the request body. The endpoint returns `items` and a `limited` flag for known truncation. Each item contains its group, scoped ID, title and description. File, document, memory and task results include the fields needed by their existing navigation actions. Each group has a six-hit ceiling. The empty All/Files view shows up to 20 root entries.

A document hit references a current citation. A memory hit belongs to the selected public conversation or an explicit link. Pending approval search returns review targets. A decision still requires the original preview and single-use authority. Task history also accepts `status=active` to select queued, running, cancelling and awaiting-approval records. [Usage, ranking and coverage](docs/ui-audit/phase-7.11/README.md)

## Operator settings

| Method and path | Contract |
|---|---|
| GET `/settings/status` | Paired read in both profiles. Returns public health and profile, workspace basename/availability, version, database lease, fixed local endpoint, connector state, schema defaults and available effective agent values. Configured mode adds staged workspace basename, endpoint validity, saved changes and restart requirement. No model-service probe is performed. |
| GET `/settings/models?model=qwen2.5:3b` | Explicit, paired Ollama inventory through the fixed IPv4 loopback service. Reads tags and loaded models. Queries capabilities only for the named installed model. Returns names, sizes in bytes, parameter/quantization labels, nullable load and declared capability status, and available RAM in bytes where supported. Missing tags are absent from the inventory. Malformed or unavailable service returns 503. Timeout returns 504. |
| GET `/config` | Configured profile only. Public settings and per-provider credential presence. The opaque ETag identifies the saved revision. |
| PUT `/config` | Send `{"patch":{"agents":{"defaults":{"temperature":0.2}}}}` with the ETag in `If-Match`. A write-only credential patch uses `providers.openai.apiKey`. An empty value removes it. A successful response returns the new ETag. Workspace edits are staged for restart. Model selection validates installed capabilities and the fixed endpoint before saving. Validation failures return 422, storage failures 503 and stale revisions 409. |
| POST `/config/reload` | Re-read saved settings with the current ETag in `If-Match`. Returns `reloaded` and a change list, or `restart_required` and the structural fields. Active work or obsolete revisions return 409. Failed provider construction leaves the previous runtime in service. |

The browser always sends the saved revision on writes and reloads. Legacy clients may omit the precondition. Changes to individual execution limits merge with saved limits. The provider adapter applies the smaller of the output ceilings and reserves capacity for input. The daemon's model context allocation is independent. [Operator walkthrough](docs/ui-audit/phase-7.10/README.md)

## Desktop readiness

The shell requests `GET /health?workspace=true` after pairing. This returns the existing health fields plus `workspace.available` and `workspace.name`. The name is the final directory component of the authorized, currently pinned workspace. An inaccessible or replaced root returns false and null. The default `GET /health` response stays compatible with existing clients. Model readiness describes the local runtime's routing state. The status read performs no inference.

## Saved question with evidence

The run-status endpoint has a nullable `answer_status`. A current grounded response has one of `supported`, `partial`, `conflicting`, `insufficient` or `ambiguous`. A completed run can have any of these factual outcomes. Old runs, ordinary turns and unavailable answers have a null assessment. The saved Terminal displays this field and the source inspector resolves each citation separately. Multiple citations can reference different line spans in the same file. [Scope and evaluation](PHASE61_GROUNDING.md)

```json
{"client_id":"11111111-1111-4111-8111-111111111111","prompt":"When does the survey flight leave?","search_query":"survey flight departure"}
```

The accepted status includes `id`, `conversation`, `status` and `deadline`. A completed status includes `response` and `citations`. The agent selects exact quotations from retrieved candidates. The application checks the containing lines and returns an extractive answer. With insufficient evidence the answer says so and returns an empty citation list. A stored message is historical. The current result read verifies source bytes again.

An event page has this shape. Values are illustrative.

```json
[{"run":"example-run","seq":18,"kind":"running","at":1800000000.0}]
```

## Rehearsal

```json
{"operation":"edit","target":"draft.txt","content":"Approved wording"}
```

Inspect the preview. Send `{"approval":"<receipt from preview>"}` to its decision URL. After a lost confirmation response, inspect the run. A re-pair invalidates outstanding authority.

## Compatibility and retention

`POST /execute` accepts the existing prompt and user label. Send an optional `client_id` or UUID `Idempotency-Key` header. If both are present they must agree. The success body retains response, user ID and session key. The handler returns the run ID, Location and request key in headers. A 504 from the compatibility waiter can precede completion. Reuse the key to join active work, or GET its status. Old callers that omit a key cannot deduplicate a lost request across retries.

Saved conversation keys and outcomes live until the owner deletes the conversation/history. Deleting or expiring evidence or dependent memory can make the answer unavailable sooner. One-shot text is delivered only to active waiters. A retry after delivery can return 410 and a receipt location. One-shot receipts become eligible for retirement 24 hours after creation, with bounded cleanup on temporary admissions. Rehearsal receipts live with their synthetic workspace history. Approval credentials last at most 120 seconds. Deleting retained identities ends their deduplication guarantee.

`POST /library/conversations/{cid}/turns` uses the same service and retains its synchronous saved-answer shape. Its older excerpt mode returns labeled matching passages. The asynchronous search workflow selects evidence before answering.

| Condition | HTTP behavior |
|---|---|
| Invalid or expired pairing, untrusted origin, denied capability | 401 or 403 |
| Missing run or conversation in this workspace | 404 |
| Same UUID with different input, consumed receipt or stale preview | 409 |
| Expired temporary response or pending approval | 410, or 409 after authority cleanup |
| Oversized body or invalid fields | 413 or 422 |
| Admission limit | 429 |
| Model, runtime or storage unavailable | 503 |
| Compatibility wait deadline | 504 with run location |

Async execution errors are terminal run records. A successful GET means the status was retrieved. Inspect the status and error fields for the task outcome.

## Phase 7.06 workspace and document contracts

All Files requests use the paired session and the existing workspace permission boundary. Paths returned to the desktop are relative to the selected root. A directory size of `null` means unavailable. A file size of `0` means empty. The existing listing, file download, citation lookup and index-count response shapes remain available.

| Request | Desktop behavior |
|---|---|
| `GET /workspace/files` with `page_size` | A directory returns `entries`, `total` matches within the scan and `limited`. A file returns its metadata. Parameters include `path`, `offset`, `page_size` (1–100), `term` (up to 200 characters), `recursive`, `order` (name, type, size, modified), `descending` and `kind` (all, folders, documents, indexed, unindexed). Recursion requires a nonempty filename query. Each request examines at most 2,048 directory entries across 64 folders. A partial or interrupted subtree sets `limited`. The legacy listing retains its 256-entry cap. |
| File metadata | `extension`, `previewable`, `eligible` and `indexed` describe the current path, preview format, index type/size eligibility and recorded index membership. Indexing subsequently validates content, UTF-8 and chunk limits. A status check reads the current version explicitly. |
| `GET /workspace/files/read?path=…&preview=true` | Returns inert UTF-8 text with `first_line`, `truncated` and optional inclusive `highlight`. Ordinary previews display up to 65,536 bytes and 400 lines. One extra byte detects truncation. Unsupported or binary content returns 415. |
| Same preview with `reference` | Resolves the indexed citation and verifies the path and digest of the opened bytes (indexed documents up to 512,000 bytes). Returns a window around the cited range. Invalid, mismatched or stale versions return 409. Missing files return 404. |
| `GET /library/documents/index?details=true` | Returns the total document count and a page of `{path,status}` items. Accepts `offset`, `limit` (default 8, maximum 16), or one relative `path`. `indexed` means the current byte digest matches, `outdated` indicates a changed digest and `unavailable` indicates that current content could not be verified. |
| Existing index and search actions | Explicit POST refresh is idempotent for unchanged content. DELETE keeps the file and purges dependent stored evidence and answers under the existing retention policy. POST search returns versioned passages using SQLite FTS5 or the existing bounded lexical fallback. |
| `POST /library/conversations/{cid}/runs` | Optional `compare_with` adds one distinct document to an explicit `document` and `search_query`. Alternatively, `document_action: "overview"` requests up to three representative passages from the selected index. These fields participate in the existing client UUID replay check. Saved submissions retain their local-execution, cancellation, transaction and source-validation rules. |
| `GET /health?workspace=true` | The `rehearsal` flag tells the desktop whether to offer the synthetic approval workflow. The server enforces permission on every operation. |

[Running-application acceptance and resource measurements](docs/ui-audit/phase-7.06/README.md)

## Phase 7.07 memory controls

The following paths are relative to `/library/conversations/{cid}` and require the current paired owner. Mutations use the existing trusted-origin checks. All data comes from the selected workspace's leased database.

| Operation | Contract |
|---|---|
| `GET /memory-page` | Returns `{total,items}` from one snapshot after expiry cleanup. Accepts Unicode substring `term` (up to 200 characters), `category` (fact, project, summary, legacy), `expiration` (permanent or scheduled), `origin` (owned or linked), `order` (updated or created, newest first), `offset` and `limit` (default 20, maximum 100). Items include the owning conversation and revision. |
| `POST /memory` | Creates a reviewed fact or project note. Body limit 2,000 characters. Optional fields include future Unix timestamp `expires`, owner-defined `subject` (120 characters) and an originating `source_message` from a user turn in the same conversation. Duplicate text or occupied subject returns 409. Blank or recognizable secret text returns 422. |
| `PATCH /memory/{mid}` | The owner conversation supplies the new values and current `revision`. A conflict returns 409 and preserves the committed record. A generated summary can be inspected and forgotten. |
| `DELETE /memory/{mid}?revision=n` | The manager uses a version-checked delete for forgetting and immediate expiry. Automatic expiry uses the same retention policy. The earlier API shape without a revision remains available. |
| `POST /memory/{mid}/link` | Body contains destination conversation ID and source revision. Adds an explicit reference to a reviewed fact or project note in the same workspace. Repeating the link at its current revision is idempotent. |
| `DELETE /memory-links/{mid}?revision=n` | Removes this conversation's reference and invalidates dependent context. The source record remains in its owning conversation. |
| `GET /memory/{mid}/origin` | Returns the authorized source conversation and optional originating run ID. The existing run and citation APIs check availability and version before showing evidence. |
| `GET /memory-export` | One JSON snapshot containing the conversation ID and all retained authorized memory records, including linked records and labeled generated or imported records. Ignores list filters and pagination. Screens protected text and excludes purged records. |

Subscriptions are unnecessary. The desktop reads on navigation, edits, explicit refresh and visible expiry, and signals local views after mutations. The compatibility list and conversation export remain available. [Memory architecture](MEMORY_ARCHITECTURE.md) · [Acceptance report](docs/ui-audit/phase-7.07/README.md)

## Paired notification updates

The desktop adds the optional nonnegative integer `notices_after` to `GET /health?workspace=true`. Ordinary health clients keep their existing response. With an available workspace, the extension returns `notices.cursor`, `items` and `external`. Durable rows carry sequence, event time (Unix seconds), an allowlisted kind, run ID, conversation and optional approval origin. External connector rows carry an independent sequence, run ID, kind, time and external flag. Each list is bounded at 64. The client advances each cursor only after a successful read. A missing or null projection means updates are unavailable. Workspace readiness remains available independently of the history read.

The projection uses the existing authenticated workspace lease and the current pairing boundary. Private one-shot runs, prompts, filenames, previews, receipts, responses and error text are excluded. Existing read routes revalidate notification destinations. [Event lifecycle and limits](docs/ui-audit/phase-7.12/README.md)

## Desktop validation of workspace health

For the paired workspace view the desktop checks status, profile, agent readiness, model value and the availability and name of the workspace. It checks the rehearsal flag when supplied. A projected feed includes a nonnegative safe-integer cursor and row arrays with valid sequence numbers, times and run identifiers. The client validates the projection before advancing its cursors. A malformed HTTP 200 puts the desktop in its interrupted state. A subsequent valid response restores connectivity. Pairing from another tab still transfers ownership and invalidates outstanding previews. [Integration evidence](docs/ui-audit/phase-7.14/README.md)

## Session handover and identity

| Operation | Observable contract |
|---|---|
| Pair and reopen | `POST /session` consumes the current one-use terminal code. A new tab and a refreshed page start at pairing. The returned bearer is held only in that page's memory. |
| Replace or expire | A previous bearer receives HTTP 401 on protected reads and writes. The second pairing makes a new owner current for the same workspace. Expiry or restart requires fresh pairing. |
| Resume a saved turn | A newly paired client can read the same conversation and receipt. The same client UUID with an identical payload resolves to the retained receipt in that conversation. Changing the payload returns 409. An HTTP request ID is a diagnostic correlation value. |
| Resolve a pending preview | The former bearer receives 401. The new bearer can inspect durable history, but the former decision receipt receives 409 and its pending preview lookup returns 404. A fresh preview requires a new intentional operation. |
| Observe active work | A running receipt may still show running until the next authority checkpoint. Under controlled release the original active and queued runs both ended as failed with `permission_denied`. Reopening the conversation did not resubmit either one. |

The paired desktop supports a single local operator. Workspace data survives authentication changes according to its own retention rules. A run ID, conversation ID or idempotency key alone grants no authority. [Session sequence diagram](SYSTEM_ARCHITECTURE.md#pairing-scope-and-settings) · [Integration checks](docs/ui-audit/phase-7.14/JOURNEY_G_REVIEW.md)

## Phase 9 API disposition

The Phase 8 action contracts above remain current. Experimental protected-edit and restore fields were tested only in a disposable checkout; they are outside the retained API. Recovering original bytes through the current API requires an independently known original and a second approved edit. [Phase 9 evidence](PHASE9_COMPLETION_REPORT.md)
