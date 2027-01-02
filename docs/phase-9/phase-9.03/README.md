# P09.03 · Windows reversible file restoration

**Decision: reject the optional undo feature.** All eleven originals were restored through the paired rehearsal application. One mandatory storage requirement failed. Transactional NTFS (TxF) writes rollback data outside the application's snapshot store. The protected edit itself can put the old document there. Neither clearing the store nor revoking its owner controls that copy. The tested product for release remains Phase 8 at `58e170df75b9c87d566abb72ff125f028fbf6b52`. [Independent review](../../../PHASE9_INDEPENDENT_REVIEW.md) · [50 gates and original 60-gate reassessment](ACCEPTANCE.md) · [Inventory](inventory.json)

## Where the old writer failed

1. An approved rehearsal edit retained the exact original UTF-8 bytes in the owner's bounded RAM store. Preview decoded those bytes and identified the edited file. Both steps succeeded.
2. On restore, `reversible.guard` used `open_for_observation`, which called `CreateFileW` with generic read access and `FILE_SHARE_READ`. It kept the handle open while `file_runs.apply` committed the SQLite intent, validated the receipt and called `actions.apply_file`.
3. The writer created a temporary sibling of the rehearsal root on the same volume, wrote the original text, flushed and synced it, rechecked the preview, then called `temp.replace(path)`. Windows CPython implements this name-changing operation through `MoveFileExW` with replacement enabled. On the synthetic file, both the Python call and the direct native call returned **5 (access denied)**. The native `ReplaceFileW` call returned **32 (sharing violation)** with the same guard. The guard blocked even the application's own independently opened writer.
4. The writer removed its temporary file in `finally`, and the guard closed when the context unwound. The workspace layer mapped the denied operation to HTTP 403. Durable reconciliation saw the edited bytes still present and recorded `uncertain`. A complete preview or a consumed approval had never proved a file effect. [Native receipts](feasibility.json) · [Archived application result](../phase-9.02/trial.json) · [Python os.replace](https://docs.python.org/3.12/library/os.html#os.replace) · [CPython Windows implementation](https://github.com/python/cpython/blob/3.12/Modules/posixmodule.c)

Windows checks a proposed open against the access and sharing modes of existing opens. Read sharing allows other readers, write sharing allows compatible writers, and delete sharing allows compatible deletion or renaming. These permissions last as long as the handle. Naming a destination in an atomic replace supplies no condition that it must still be the previously inspected file. [CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) · [MoveFileExW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw) · [ReplaceFileW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-replacefilew)

## Publication alternatives

| Mechanism | Access, identity and competing saves | Interruption, integration and cost |
|---|---|---|
| Strict read guard and staged writer | Requires read on the target, staging access and permission to replace the name. The validated handle stays open through publication. Read-only sharing blocks external writers and the original publisher. | Existing cleanup and reconciliation preserve the complete edited file. Simple integration, zero successful restores. |
| Delete sharing and native replacement | `ReplaceFileW` succeeded with share masks 5 and 7. `Path.replace` and `MoveFileExW` still returned 5 for all four masks here. An independent process renamed the observed file and put another at the same name while the read/delete-sharing handle remained open. | A successful named replace can act on the new occupant. Rechecking immediately before the call leaves an interval. A refused native call must also account for the API's documented intermediate rename outcomes. |
| Release guard then use existing writer | Requires ordinary dir/staging and replacement rights. Once the handle closes, an independent editor can save before the published name is resolved. | Staging avoids a torn output. The reported low cost cannot compensate for a lost update. A Python or SQLite mutex would coordinate only participating callers. |
| Write through the validated handle with a SQLite intent | Requires file read/write. A restrictive open can bind validation and writes to one file and exclude writers. A durable hash supplies an expected end state. | A forced exit after flushing 4,200 of 8,400 bytes left exactly half of each version. An intent alone cannot reconstruct the remainder after RAM is lost. Persisting another full image creates a storage obligation. |
| Park, then publish at an unused name | Requires directory rename/create rights. No-replace respects a competing publication. The old file has a separate name until cleanup. | A real process exit left the public path absent and the parked contents intact. Recovery would have to disambiguate the name, the parked document and later edits while retaining another document on disk. |
| TxF on the same handle | The candidate opens an existing target for read/write within a transaction, allows read sharing, checks the resolved handle, single-link regular document evidence, file ID, mtime, size and digest. It writes, truncates, verifies the full bytes, closes the file handle, rechecks authority, commits and closes the transaction. Errors roll back. | Windows supplies writer exclusion and isolated file contents through commit. SQLite is a separate transaction. This adds native interop, conflict handling and recovery ambiguity. More importantly, TxF's documented on-disk undo files defeat qualification of the storage bounds. |

The standalone 8,400-byte comparison uses one warm-up and 20 samples per operation. Setup and staging are outside the recorded interval. Median/p95 timings (ms) were 0.51/0.58 for strict refusal, 9.87/11.72 for delete-sharing native replacement, 0.79/0.93 for releasing the guard then replacing, 1.12/2.67 for an ordinary in-place flush, 1.28/1.51 for park/publish and 10.88/13.12 for the isolated transaction. These observations compare code paths with different guarantees. [Timing distributions and actual interrupted contents](alternatives.json) · [Microsoft TxF isolation](https://learn.microsoft.com/en-us/windows/win32/fileio/txf-basic-concepts) · [TxF disk writes](https://learn.microsoft.com/en-us/windows/win32/fileio/performance-considerations-for-transactional-ntfs)

## Reproduce on Windows

Use a fresh writable checkout at the specified revision with the Phase 9 evidence present. The original verifier expects the previously qualified production frontend in `os_frontend/dist`, the project's Python 3.12 environment, populated offline wheel/uv caches, Node 24, installed frontend and bridge dependencies, and the previously provisioned local browser and MCP fixtures. Run from the repository root. The candidate builder refuses to replace an existing scratch checkout. Store copies of the JSON receipts before repeating an experiment in the same checkout.

~~~powershell
$study = 'docs/phase-9/phase-9.03'
$py = (Resolve-Path 'llm-os/.venv/Scripts/python.exe').Path
$node24 = Get-Item "$env:LOCALAPPDATA/npm-cache/_npx/fc23813621ce8aaa/node_modules/node/bin/node.exe"
$env:Path = $node24.DirectoryName + ';' + $env:Path
$env:UV_OFFLINE = '1'
$env:PIP_NO_INDEX = '1'
$env:npm_config_offline = 'true'
function Run([scriptblock]$command) {
    & $command
    if ($LASTEXITCODE -ne 0) { throw "Verification exited with $LASTEXITCODE" }
}
Run { git rev-parse HEAD }
Run { & $py -I -X utf8 "$study/feasibility.py" }
Run { & $py -I -X utf8 "$study/termination.py" }
Run { & $py -I -X utf8 "$study/alternatives.py" }
Run { & $py -I -X utf8 "$study/prepare.py" }
Run { & $py -I -X utf8 "$study/recovery.py" initial }
Run { & $py -I -X utf8 "$study/correct.py" }
Run { & $py -I -X utf8 "$study/recovery.py" }
Run { & $py -I -X utf8 "$study/review.py" }
Run { & $py -I -X utf8 "$study/eligible.py" }
Run { & $py -I -X utf8 "$study/application.py" trial }
Run { & $py -I -X utf8 "$study/application.py" paired }
$trial = (Resolve-Path '.dist/phase-9.03/os_frontend').Path
Copy-Item -LiteralPath 'os_frontend/node_modules' -Destination (Join-Path $trial 'node_modules') -Recurse
Run { npm.cmd --prefix $trial run build }
Run { & $py -I -X utf8 "$study/browser.py" baseline }
Run { & $py -I -X utf8 "$study/browser.py" candidate }
Run { & $py -I -X utf8 "$study/regression.py" }
Run { & $py -I -X utf8 "$study/verify.py" }
~~~

The browser walks the real Approvals, Task Manager, Notification Center and Files interfaces with loopback-only traffic. Actual file contents, the terminal run and reuse of the receipt are independently checked. The application harness uses the original 11 documents and pair ordering and replaces the old assertion expecting HTTP 403 with a successful response **and exact file bytes**. All writes and hard stops concern synthetic workspaces. The only model calls go to an in-process fixture. Running the retained regression re-creates a temporary source and build tree. [Application receipts](trial.json) · [Independent editor, model isolation and citations](review.json) · [Browser](browser-candidate.json) · [Retained regression](regression.json)

## Rollback and scope

The complete [incremental patch](candidate.diff) applies over the original P09.02 candidate. Applying it in a temporary source copy reproduced all four updated Python syntax trees from the tested candidate. [Patch verification](source.json)

The materializer reconstructs the archived source under `.dist/phase-9-trial` and builds the new candidate in `.dist/phase-9.03`. The retry/uncertainty correction applies only there. Excluding the scratch checkouts leaves the production source and build untouched. A developer reproducing the experiment can close the fixture processes and remove only their own scratch copies after verifying their resolved paths. No application database migration or restoration is required. The original Phase 9 files remain verifiable against the before-work hashes. [Intake](intake.json) · [Current inventory](inventory.json)

This evidence covers local Windows process death and ordinary and replacement-style saves. It does not establish power-loss durability, media erasure, TxF availability on other volumes, or a cross-filesystem contract. Windows may remove or limit TxF support. The harness used documented filesystem APIs. It did not open the system transaction logs directly or change Windows configuration. Manual assistive-technology checks and P04.03 live qualification retain their original scope. [Microsoft TxF support guidance](https://learn.microsoft.com/en-us/windows/win32/fileio/transactional-ntfs-portal) · [Deployment assumptions](https://learn.microsoft.com/en-us/windows/win32/fileio/deploying-transactional-ntfs)
