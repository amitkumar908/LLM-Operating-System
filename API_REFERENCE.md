# Phase 6 desktop API

A saved synchronous caller that attaches to an existing run can disconnect independently. Disconnecting the synchronous caller that created a saved run requests cancellation and waits for cleanup. A saved Terminal that loses the submission response looks up its client UUID. Once that lookup confirms acceptance, a deliberate repeat gets a fresh UUID. The current-source view also checks that the original cited line span can still be opened. [Independent API verification](PHASE6_INDEPENDENT_REVIEW.md)

Pair against the loopback server. Send the in-memory bearer token on protected requests and a trusted loopback Origin on mutations. Workspace and owner scope come from the paired server and its leased database. A user label in a request carries no authority. Generated OpenAPI describes the model fields and validation bounds.

| Method and path | Contract |
|---|---|
| POST `/library/conversations` | Supply a title. Returns 201 and a conversation ID. |
| POST `/conversations/{cid}/runs` | Supply a client UUID, prompt of 1–16,000 characters and optional search query up to 512 characters. New or active work returns 202 and Location. Equivalent terminal replay returns 200. |
| GET `/runs/{rid}` | State, conversation, client ID, timing, provider/model, sanitized failure, usage, available current response and versioned citations. |
| GET `/conversations/{cid}/runs` | Ordered run summaries. Use `after` with the last sequence and `limit` from 1 to 100. Optional `client_id` resolves a submission whose acceptance response was lost. |
| GET `/runs/{rid}/events` | Ordered JSON pages of up to 100 records with sequence, run ID, kind and Unix timestamp. Use `after` to resume. |
| POST `/runs/{rid}/cancel` | Returns current state. Active work can first return cancelling. Repeat safely or poll for cleanup. |
| POST `/actions` | Create/edit/rename require rehearsal policy. Supply a UUID Idempotency-Key header for retry-safe preview creation. Returns run ID, receipt, expiry, original and proposed text, operation and diff. Terminal replay returns run and status. |
| GET `/runs/{rid}/approval` | Read a pending rehearsal preview under its original session and resource version. |
| POST `/actions/{rid}/{choice}` | Send the receipt with choice `approve`, `reject` or `cancel`. A changed preview or repeated confirmation returns conflict. |
| POST `/library/documents/index` | Explicitly select authorized relative paths for retrieval. |
| GET `/library/documents/citation?reference=…` | Resolve the document version and line range against current authorized bytes. An unavailable version returns 404. |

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
