# Phase 7.10 Settings and local model configuration

## Selecting qwen2.5:3b on Windows

1. Start the existing backend from the `llm-os` directory with `.\.venv\Scripts\python.exe server.py --configured`. In a second terminal in `os_frontend`, run `npm.cmd run dev`. Open `http://127.0.0.1:5173` and pair with the one-use backend terminal code. The local read-only and rehearsal profiles can inspect inventory. Saving a model requires the configured profile.
2. Open **Settings → AI models → Check local connection** with Ollama running locally. Choose **qwen2.5:3b** under **Installed model**. Inspect the tag, quantization, disk size, load status and advertised capabilities. Select a tag advertising both completion and tools. If discovery fails, check the local Ollama service and click **Refresh installed models**.
3. Click **Use selected local model → Save**. Check **Saved selection**. Click **Hot Reload** after active work finishes. Check that **Active runtime model** shows **qwen2.5:3b**. If a workspace or other structural change is pending, restart the configured backend, pair again and check the active model.
4. Selecting a model keeps the existing generation limits. The application context budget controls request assembly. Ollama manages its own context allocation and model lifetime. This sequence reads metadata and constructs a client. Model loading, inference quality and tool reliability require separate qualification.

The selected model belongs to the configured profile. That profile supports temporary desktop requests. Saved-conversation execution uses the local profile and its separate `LLM_OS_LOCAL_MODEL` startup selection. Changing the configured model or numeric history ceiling does not write local-profile environment variables. Per-record expiry and reviewed memory edits act on the currently authorized workspace through Memory Manager.

## Configuration audit

| Source or component | Ownership and precedence | Phase 7.10 behavior |
|---|---|---|
| Configured desktop | At startup the server reads the configured user's `~/.nanobot/config.json` through the existing strict reader. Explicit file fields take precedence over environment defaults. Missing config uses `Config()`, including supported `NANOBOT_` nested environment settings with `__` separators and schema defaults. | The public model exposes an allowlist. The backend patches the latest complete configuration, encrypts protected sections and atomically replaces the file. A failed read or write leaves the current runtime available. |
| Local profile | Explicit workspace precedes `LLM_OS_WORKSPACE`, then the disposable default. `LLM_OS_LOCAL_MODEL` selects an optional local adapter. Rehearsal uses an app-owned workspace. | Uses its existing startup rules. The Settings page explains how to enter configured mode. No write route or credential editor is available here. |
| Running agent | Configured mode snapshots the startup configuration. A successful hot reload replaces eligible runtime values. The saved file can therefore differ from the active agent. | Save and Hot Reload are separate. Active execution blocks reload. Changing the document directory, tools, gateway or channels requires restart. Failed construction preserves the working binding. |
| Providers and credentials | The general registry supports additional adapters. Production desktop inference accepts the custom adapter at the fixed Ollama loopback base. The separate OpenAI document integration uses a fixed destination. | Discovery checks advertised capabilities before saving a changed selection. Ordinary desktop inference exposes local model, temperature, output cap, execution limits and timeout. Reasoning effort and arbitrary provider URLs are unavailable. The write-only OpenAI credential is for explicit document approvals. |
| Browser preferences | Theme, navigation width and supported floating-window dimensions use the existing browser preference keys. System theme and reduced motion follow device preferences. | Current tab changes take effect immediately. Theme and navigation width listen for storage changes. Only non-secret configuration edits live in the shared in-memory draft. Refresh reads the saved revision. |
| Workspace and memory | The server validates the chosen directory through the existing pinned workspace boundary. The SQLite lease, history, index and approvals belong to that server/workspace. | Enter an existing absolute local directory, confirm, save and restart. The old workspace stays active until restart. Saved history context respects the message ceiling and keeps whole turns. Reviewed memory, expiry, export, index selection and confirmed deletion use their existing application workflows. |

A synthetic precedence probe set `NANOBOT_AGENTS__DEFAULTS__TEMPERATURE` to 0.7. Both a missing file and an omitted temperature resolved to 0.7. An explicit configured temperature resolved to its file value of 0.2.

Previously, Settings could patch a subset of agent fields, migrate protected configuration and reload the agent. It lacked installed-model discovery, saved-versus-active context, conflict detection between editors and dedicated workspace, memory and diagnostics sections. The application continues to use one backend configuration file. Browser presentation preferences and a process-local runtime snapshot serve separate purposes.

## Interpreting status

- **Installed** means the daemon listed the tag. **Loaded** means its process list contains that tag. Older daemons can leave load status unknown. A selected tag missing from inventory is reported.
- **Reachable** means the metadata requests succeeded. **Routing ready** means the application's runtime consumers are running. Advertised capabilities come from model metadata. Neither observation verifies generation or tool behavior.
- Windows available RAM is an instantaneous OS reading. The low-headroom warning compares available bytes to model bytes on disk. Both are approximate inputs for planning. This check does not predict actual allocation, GPU use or latency.
- The database indicator reports an open history lease. A fresh workspace can open storage on its first authorized use. Starting a new workspace does not index or move source files. Saved memories, exported copies, index entries and source documents have independent lifetimes.
- Diagnostics copies version, profile and readiness flags. Model names, directory names, full paths, prompts, tokens, credentials and approvals are excluded from the clipboard report.

## Verification

Use the installed backend interpreter and `llm-os/tests/smoke/verify_phase3.py` from the repository root with the suites `settings`, `core`, `permissions`, `phase5`, `phase6`, `recovery`, `browser`, `tasks`, `task-checklist`, `approvals`, `memory`, `assistant` and `files`. Build the production bundle with `npm run build` in `os_frontend`. Run `npm run test:windows` there for the window-state checks. All settings tests use disposable configuration and synthetic data. The Ollama fixture returns metadata without performing inference.

| Verification | Result |
|---|---|
| Original Settings checklist | 50/50, with each requirement mapped to implementation and tests |
| Complete offline backend | 506 passed, including all 496 baseline tests and 10 new Settings cases. One existing optional Matrix skip. |
| Production Settings browser | Four workflow groups passed, including a second-tab theme change, unavailable connection, stale revision, credential rotation, model selection and reload. |
| Browser and protocol | 13 passed, including isolated development-proxy and same-origin workspace restart checks. |
| Permissions, database and workflows | 54 permission, 36 Phase 5 persistence, 21 Phase 6 workflow and five crash-recovery checks passed. These focused suites overlap backend coverage. |
| Task Manager and Approval Center | Six Task Manager, six checklist regression and four Approval Center groups passed. |
| Assistant, Files and Memory | Six, four and four browser groups passed, respectively. |
| Desktop shell and windows | Shell workflow verifier passed at eight sizes. Seven window management checks passed. |
| Static and build | TypeScript, Vite production build, scoped Ruff, backend-wide critical Ruff rules and Git whitespace checks passed. |

One Task Manager fixture initially raced the worker by assuming that admission meant completion. Its final form waits for the original synthetic run to finish before admitting the second one. The production single-active-run restriction stayed in force. An Approval Center browser fixture also exceeded its server shutdown timeout in a parallel run and passed when rerun separately. The Settings tests use a network guard and mocked metadata, so these results establish application behavior without loading either installed model or measuring live inference.

[Numbered workflows and evidence](ACCEPTANCE.md)

P04.03 remains mandatory for Phase 10 under its original thresholds. Phase 7.11 requires separate owner authorization and its original acceptance checklist saved in the repository at implementation start.
