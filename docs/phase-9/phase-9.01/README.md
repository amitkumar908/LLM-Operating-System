# P09.01 · Measuring recovery before undo

**Question.** Can an owner reverse one approved edit of an existing rehearsal file without retaining and retyping the previous draft? The control was the clean Phase 8 commit `58e170df75b9c87d566abb72ff125f028fbf6b52`. The owner selected this one optional experiment under P09.01 and P09.02.

The existing approval dialog shows the before and after text. After approval, the preview returns 404. The task record supplies a status and the file intent supplies content digests for reconciliation. Neither provides original bytes. The automation first edited each disposable document, confirmed that its consumed preview was unavailable, then submitted a second ordinary edit with an independently held copy of the original. The API restored 11/11 such files: short and long English, Hindi, Hinglish, mixed Unicode, emoji, Markdown, LF, CRLF, empty and a 32,768-byte text. Without an external copy, there is no measured manual recovery time or generally recoverable byte sequence.

| Input | Edit approval median / p95 (ms) | Second edit preview + approval median (ms) |
|---|---:|---:|
| Short, 18 bytes | 26.33 / 28.60 | 51.75 |
| Medium, 8,400 bytes | 27.02 / 28.55 | 63.37 |
| Limit, 32,768 bytes | 27.71 / 31.40 | 62.71 |

Each row has 20 measured samples after one warm-up. The elapsed time covers local authenticated ASGI requests and real filesystem/SQLite work. It excludes thinking, typing, decision time and browser transport. The separate browser check counted six controls from Approvals through confirmation: open Actions, choose Edit, enter target, supply original, preview, approve. Closing the result was one further click. Even with known original text, Chrome normalized the CRLF input to LF in the textarea. The byte-exact API result above and this browser result describe different interfaces. [Machine samples](baseline.json) · [Browser measurement](../phase-9.02/browser-baseline.json)

The plan fixed four limits before candidate evaluation: 32 KiB per existing supported file, 256 KiB total original payload, 32 records and 30 minutes. The extra protected-edit p95 allowance was 10 ms, the automated workflow gate 150 ms p95, and success required independently approved, exact restoration plus zero unauthorized or duplicate effects. Full-store protection fails closed. Security and exactness gates take precedence over latency. [Plan and decisions](../../../PHASE9_REVERSIBLE_ACTIONS_PLAN.md) · [Individual acceptance results](ACCEPTANCE.md)

Reproduce on Windows from the project root with the existing offline Python environment:

```powershell
$py = (Resolve-Path 'llm-os/.venv/Scripts/python.exe').Path
& $py -I -X utf8 docs/phase-9/phase-9.01/baseline.py
if ($LASTEXITCODE -ne 0) { throw 'Baseline failed' }
```

The runner creates its own temporary profile and rehearsal. Repeating it refreshes its local timing receipt.
