# LLM Operating System — project master plan

**Integrated verification · 28 December 2026.** P07.14 ran the production and development desktops. All 100 numbered workflows passed. The owner retained single-owner pairing and revised Journey G to require secure handover. A–F and the revised G passed on both desktops, including all 25 handover checks. Original G failed under its historical simultaneous-owner wording. Independent Phase 7 review is next. The release checklist below retains the deferred human checks and original P04.03 thresholds. [Completion report](PHASE7_COMPLETION_REPORT.md)

**Current status · 28 December 2026.** Phase 6 is checkpointed at 544295d75f39. The owner accepted the P07.03.1 working baseline. P07.05 Assistant and conversation management passed offline functional qualification on the P07.04 desktop. P07.06 verified all 40 Files and document workflows on synthetic workspaces. P07.07 verified owner-controlled memory and explicit conversation links. P07.08 verified task history, execution monitoring and recovery on synthetic workspaces. P07.09 implemented the Approval Center and verified its 40 listed workflows. All 45 original P07.08 workflows passed, closing the P07.09 handoff. P07.10 verified 50/50 Settings workflows using isolated configurations and metadata fixtures. [Settings report](docs/ui-audit/phase-7.10/README.md). P07.11 verified all 50 universal command palette workflows. [Palette report](docs/ui-audit/phase-7.11/README.md). P07.12 verified 50/50 onboarding and notification workflows in the local desktop. [Onboarding and notification report](docs/ui-audit/phase-7.12/README.md). [Numbered verification record](docs/ui-audit/phase-7.08/ACCEPTANCE.md). [Approval Center report](docs/ui-audit/phase-7.09/README.md). [Task Manager qualification](docs/ui-audit/phase-7.08/README.md). [Memory acceptance and measurements](docs/ui-audit/phase-7.07/README.md). [Files acceptance and measurements](docs/ui-audit/phase-7.06/README.md). [Assistant acceptance and remaining limits](docs/ui-audit/phase-7.05/README.md). External visual review and optional cosmetic improvements are deferred until the end of functional implementation. P04.03 remains mandatory at P10.02 under its original thresholds. [Window qualification](docs/ui-audit/phase-7.04/README.md) · [Phase 7 tracker](PHASE7_UI_UX_MASTER_PLAN.md#37-progress-tracker) · [Phase 6 acceptance](PHASE6_ACCEPTANCE.md).

**Phase 0 decision · 26 December 2026.** Keep the project private and develop it as a single-user, local workspace assistant. The existing agent can complete a file-tool round trip in an isolated test. A reproducible installation, a successful frontend build, reliable conversation continuity and an enforceable permission boundary are the first release gates.

**Audited baseline** · Independent import `1c2beba` on `main`. The baseline has 147 tracked files and one commit. The upstream history is linked in [ATTRIBUTION.md](ATTRIBUTION.md). Phase 0 used the local checkout as the implementation record. Later sections describe proposals. A checked task means its specified evidence exists. An integration with source support still needs a live acceptance test before it can be advertised.

[Architecture and flows](#9-architecture-diagrams) · [Measured baseline](#15-performance-assessment) · [Issue register](#18-complete-issue-register) · [Roadmap and estimates](#28-phased-implementation-roadmap) · [Decisions for the owner](#38-known-risks-and-unresolved-decisions)

**Acceptance records.** When implementation of a phase or subdivision begins, save the owner's original numbered acceptance checklist in that phase's repository documentation and link it from the master plan. Preserve the wording and IDs. Record subsequent amendments separately, then map each item to its implementation, test evidence, status and any remaining gap. [Task Manager example](docs/ui-audit/phase-7.08/ACCEPTANCE.md).

## 1. Project overview

LLM OS is a user-space application that accepts natural-language requests, asks a model to select actions, executes those actions on the host or through connected services, and returns a response. The web interface resembles a desktop. Its windows are React components. Host process scheduling, filesystem permissions and device management belong to the underlying OS. The distinctive engineering work is the action loop, the adapters and the management of state across turns. See [AgentLoop](llm-os/nanobot/agent/loop.py), [server](llm-os/server.py) and [App](os_frontend/src/App.tsx).

The hackathon submission frames the original motivation as reducing context switching across research, files and communication. The impact model projects time savings from explicit assumptions. Neither document establishes realized productivity gains. The original nanobot contributor notice remains in [LICENSE](llm-os/LICENSE). [Submission](llm_os_hackathon_submission.md) · [Impact model](llm_os_impact_model.md)

## 2. Problem statement

A user who asks “summarize this file” needs the assistant to locate an authorized file, read the right bytes, give the model usable context and explain the result. A follow-up should refer to the same conversation. An action such as sharing the result requires a different permission from reading it. The code already handles much of the first turn. The current web session identity, unrestricted capabilities and limited execution feedback undermine the rest of the experience.

## 3. Target users

| Audience | Job to be done | Evidence or assumption |
|---|---|---|
| Individual laptop user | Work inside one chosen folder, optionally using a personal model account | Desktop UI and workspace-based config exist. A single trusted local operator is the proposed support boundary. |
| Developers and students | Add a tool, trace its schema and examine how a model uses it | `Tool`, `ToolRegistry`, `LLMProvider` and test modules expose these seams. |
| Messaging gateway operator | Receive requests in a selected channel and deliver answers there | `ChannelManager` and the gateway CLI configure sender allowlists and adapters. Live services require separate setup. |
| Interview reviewer | See one repeatable, explainable workflow with real evidence | A future demonstration goal. There is no measured adoption or validated enterprise workload in this checkout. |

## 4. Real-world use cases

| Workflow | Current evidence | Acceptance demonstration to earn the claim |
|---|---|---|
| Read a project note and answer a follow-up | `ReadFileTool` works in the isolated HTTP harness. Each web turn currently gets a new session. | Select a folder, summarize a public sample with line references and ask a second question in the same conversation. |
| Draft a local change | `WriteFileTool` and `EditFileTool` can write workspace files. | Preview the diff, decline it once, then approve it. Compare bytes and retain recovery information. |
| Schedule a reminder | `CronService` has timer and persistence logic. The gateway starts it. HTTP boot only constructs it. | Restart the supported host and verify one due reminder with the intended destination. |
| Retrieve information from a connected service | Search/fetch and MCP wrappers exist. The Google flow depends on an external server, consent and compatible tools. | Connect a test account intentionally, start with a read-only scope and show the source and outcome. |
| Work without sending documents to a cloud model | Custom endpoints exist in the CLI. Model compatibility and local resource needs remain unverified. | Disable external connections and complete the same read-only workflow using a tool-capable local model. |

## 5. Existing functionality

| Capability | Implementation state at the baseline | Evidence and limits |
|---|---|---|
| Tool-calling conversation | Exercised with a deterministic model fixture | 30 executions crossed the real HTTP, queue, agent, registry, file read and session paths. Live model quality is open. See section 15. |
| CLI and gateway | Implemented entry points with partial unit coverage | `commands.onboard`, `agent`, `gateway` and `channels_status`. Interactive terminal behavior on a clean PC remains open. |
| Desktop shell | Components implemented, production build fails | Windows, taskbar, chat, settings, file viewer and terminal mount through `App`. The terminal sends agent prompts. It is not a directly attached OS console. |
| Provider abstraction | Implemented, boot paths diverge | HTTP constructs `LiteLLMProvider`. CLI also selects `CustomProvider` and `OpenAICodexProvider`. Provider registry entries do not establish live compatibility. |
| Files, web, scheduling, cloud and background work | Implemented adapters with different prerequisites | Native tools register at boot. Cloud uploads use a Supabase bucket and a public URL helper. The HTTP scheduler has no running timer. |
| Channel gateway | Ten configurable messaging adapters in source | Telegram, WhatsApp, Discord, Feishu, MoChat, DingTalk, email, Slack, QQ and Matrix. HTTP is a separate bus consumer. No external account was exercised. |
| Sessions, memory and skills | Implemented with local files | `SessionManager` uses JSONL. `MemoryStore` maintains Markdown memory and history. `SkillsLoader` loads skill instructions. Browser continuity is incomplete. |
| MCP and Google authorization | Conditional integration | `connect_mcp_servers` discovers tools. `auth.py` and HTTP auth handlers depend on a specific external tool name and URL format. Status checks local token-file presence. |
| Streamed browser output and live configuration | Partial | Terminal attempts an absent streaming route and falls back. The API drops progress events. Settings persistence and runtime reload have distinct defects. |
| Semantic routing, vector memory, quantified savings, passing build | Documentation claims or unsupported interpretations | ToolRouter uses fixed keywords. No runtime vector index, document retrieval/reranking pipeline or measured savings was found. The build badge has no CI evidence. |
| Parallel execution | Partially implemented | Subagents are asyncio tasks with their own tools and a 15-step limit. The bus-driven main dispatcher serializes turns under a shared lock. |

## 6. Current technology stack

| Layer | What is actually used | Why it fits or deserves review |
|---|---|---|
| Runtime | Python ≥3.11 declared, Hatchling packaging, Typer CLI, Pydantic settings, asyncio, Loguru | Typed configuration and cooperative I/O serve a laptop application well. Hard imports and optional integrations complicate setup. |
| Web | FastAPI, Uvicorn, HTTPX clients, native asyncio queues | Typed HTTP input and a lifespan hook fit one process. FastAPI and Uvicorn are direct imports, absent as direct project dependencies. The app metadata version `2.0.0` is the API’s version. |
| Models | LiteLLM, OpenAI-compatible client, dedicated OAuth provider, JSON argument repair | Normalized messages and tool calls support multiple providers. SDK-specific failures need consistent classification and time budgets. |
| UI | React 19, TypeScript, Zustand, Vite, CSS | Ephemeral window state suits a small client store. The frontend lock resolves React 19.2.4, TypeScript 5.7.3, Vite 6.4.1 and Zustand 5.0.12. |
| Integration | MCP over stdio, SSE and streamable HTTP. Optional external Google server. Node/TypeScript WhatsApp WebSocket bridge with Baileys. Brave search and Supabase Storage. | Clear adapter roles. Each adds independent credentials, failure modes and setup. The bridge binds to loopback and supports a token handshake. |
| Data | JSON config/jobs, JSONL sessions, Markdown memory/templates, ordinary files | Inspectable local state. There is no general application database, embedding index or database query layer to benchmark. |
| Packaging and QA | npm frontend lock, unlocked Python ranges and bridge install, Dockerfile, Compose, pytest and async tests | The frontend dependency graph is reproducible from its lock. Python and bridge resolution need equivalent verification. |

Sources include [Python manifest](llm-os/pyproject.toml) · [frontend lock](os_frontend/package-lock.json) · [bridge manifest](llm-os/bridge/package.json) · [provider registry](llm-os/nanobot/providers/registry.py) · [container](llm-os/Dockerfile).

## 7. Repository structure

| Location | Responsibilities and audit scope |
|---|---|
| Root | README, architecture image, attribution, hackathon documents and `auto_commit.py`. The last script manufactures dated commits and is unrelated to running the app. Exclude it from development and release workflows. |
| `llm-os/server.py` and `auth.py` | REST API, process lifecycle, settings, Google OAuth helper and workspace browser. |
| `llm-os/nanobot/{cli,config,utils}` | Onboarding, command entry points, configuration, template sync, path and format helpers. |
| `llm-os/nanobot/{agent,bus,providers,session}` | Agent loop, background agents, native/MCP tools, prompt builder, transport envelopes, provider abstraction and persistence. |
| `llm-os/nanobot/{channels,cron,heartbeat}` | External adapters and dispatch, persisted schedules, periodic decision/notification loop. |
| `llm-os/nanobot/{templates,skills}` | Packaged prompt inputs and capability descriptions, including runtime agent instructions. Treat changes here as behavior changes. |
| `llm-os/bridge` and `llm-os/tests` | WhatsApp gateway companion, Python tests and a Docker shell smoke script. |
| `os_frontend/src` | App composition, desktop/window/taskbar components, three window apps, chat, stores and CSS. `public` holds backgrounds. |
| Deployment and examples | `llm-os/.env.example`, `config.example.json`, compose, Dockerfile and ignore files. `case/` contains four demonstration GIFs. The generated boot log is ignored. |

The inventory covered tracked paths, all Python syntax trees, both Node manifests, lock/config files, tests and documentation. Source tracing focused on entry points, data boundaries and cross-component contracts. Integration reachability was assessed from code where external services were unavailable. The previous import preserved upstream bytes and attribution. The independent history provides no earlier trend data for performance or regressions.

## 8. Current architecture

This section records the imported architecture. The [Phase 2 diagrams and capability table](#phase-2-implementation-and-verification) describe the current working tree.

The browser posts to a Vite proxy in development. FastAPI converts the request to an `InboundMessage` and awaits an in-memory future. An `AgentLoop` consumes the queue, consults its provider, runs tools, saves the turn and publishes outbound messages. The HTTP dispatcher resolves the waiting future. The CLI can call the same core directly. The gateway runs channel-specific adapters plus scheduling and heartbeat services. These entry points share classes and build different service graphs. [HTTP lifespan](llm-os/server.py) · [CLI/gateway](llm-os/nanobot/cli/commands.py) · [bus](llm-os/nanobot/bus/queue.py)

This is one stateful process per entry point. A second web worker would have its own futures, queues, locks, sessions in memory and MCP connections while sharing disk state. There is no measured need for that topology.

## 9. Architecture diagrams

All eight diagrams in this section describe the baseline. The proposal appears in section 20.

**High-level system**
```mermaid
flowchart LR
  Person[User] --> UI[Browser desktop]
  UI --> API[FastAPI]
  Person --> CLI[Typer CLI]
  Channels[Messaging adapters] --> Bus[In-process bus]
  API --> Bus
  Bus --> Agent[AgentLoop]
  CLI --> Agent
  Agent <--> Model[Configured provider]
  Agent --> Tools[Native and MCP tools]
  Tools --> Resources[Workspace or external service]
```

**Component ownership**
```mermaid
flowchart TB
  HTTP[HTTP lifespan] --> Boot[HTTP agent factory]
  Gateway[CLI gateway] --> Factory[CLI provider factory]
  Boot --> Loop[AgentLoop]
  Factory --> Loop
  Gateway --> Timer[Cron and heartbeat services]
  Gateway --> CM[ChannelManager]
  Loop --> Context[ContextBuilder and SkillsLoader]
  Loop --> Session[SessionManager]
  Loop --> Reg[ToolRegistry]
  Loop --> Sub[SubagentManager]
  HTTP --> Router[Keyword ToolRouter]
  Router --> Reg
```

**Browser request and response**
```mermaid
sequenceDiagram
  participant U as Browser
  participant H as FastAPI
  participant Q as MessageBus
  participant A as AgentLoop
  U->>H: POST /execute
  H->>H: Allocate session key and future
  H->>Q: Publish inbound
  Q->>A: Dispatch under shared lock
  A->>Q: Progress and outbound answer
  Q->>H: Dispatcher skips progress and resolves future
  H-->>U: JSON response or timeout
```

**Model execution**
```mermaid
flowchart TD
  Msg[User request] --> C[Build prompt and slice history]
  C --> M[Call provider with tool schemas]
  M --> Choice{Tool calls returned?}
  Choice -->|Yes| E[Execute each call in order]
  E --> O[Append observations]
  O --> Budget{Iterations remaining?}
  Budget -->|Yes| M
  Budget -->|No| Limit[Report step limit]
  Choice -->|No| Finish[Handle final text or provider error]
```

**Tool lifecycle**
```mermaid
flowchart LR
  Native[Built-in tools] --> R[Registry]
  MCP[MCP discovery] --> R
  R --> Schemas[Available schemas]
  Schemas --> L[Model proposes call]
  L --> Lookup[Look up registered name]
  Lookup --> Check[Validate supported schema fields]
  Check --> Run[Native tool or MCP call]
  Run --> Result[Text result or error]
  Result --> L
```

**Memory and data flow**
```mermaid
flowchart LR
  JSONL[Session JSONL] <--> S[SessionManager]
  S --> C[Recent history]
  Boot[Templates and skills] --> P[ContextBuilder]
  C --> P
  Facts[Workspace MEMORY.md] --> P
  P --> L[Model turn]
  L --> S
  S --> Archive[Consolidation model call]
  Archive --> Facts
  Archive --> Hist[Workspace HISTORY.md]
```

**Security and permission boundaries**
```mermaid
flowchart TB
  B[Browser] --> H[HTTP handlers]
  Remote[Messaging sender] --> Sender[Channel allowlist]
  Sender --> A[Agent process]
  H --> A
  A <--> Provider[Local or cloud provider]
  A --> Registry[Registered capabilities]
  Registry --> OS[Host account and files]
  Registry --> Conn[MCP process or network client]
  Conn --> Ext[Authorized external account]
  External[Untrusted documents and tool results] --> A
```

**Deployment paths**
```mermaid
flowchart LR
  UI[Vite dev server on 5173] --> Web[Host API on 8000]
  Web --> W[Host workspace]
  Web --> P[Model endpoint]
  Compose[Compose build context llm-os] --> Image[Gateway or CLI image]
  Image --> Mount[Mounted nanobot data]
  Image --> Adapter[Enabled gateway adapters]
```

The container diagram describes the intended Compose path. The current Dockerfile references a missing build input. No image build or running service was validated.

## 10. Complete execution flow

1. **Start.** Frontend `main.tsx` mounts `App`. Vite proxies five route prefixes to port 8000. The `server.py` entry point starts Uvicorn. `lifespan` loads user configuration, syncs workspace templates, constructs the model and agent, mounts MCP tools, initializes the router and starts the bus and dispatcher tasks. `_make_provider` can exit on missing configuration. [Vite config](os_frontend/vite.config.ts) · [server](llm-os/server.py)
2. **Submit.** `ChatBar.send` posts `prompt` and `user_id`. `execute` checks minimum lengths and creates `api:{user_id}:{short_uuid}`. That key serves both as session identity and response correlation. The same browser identity receives a new history on its next request. [ChatBar](os_frontend/src/components/ChatBar.tsx) · [events](llm-os/nanobot/bus/events.py)
3. **Interpret.** `_dispatch` holds a process-wide lock. `_process_message` obtains a session, sets routing context on stateful tools and builds messages from user text, templates, recent turns, skills and workspace memory. The provider receives text and tool descriptions. Its returned function name and arguments are proposals. [ContextBuilder](llm-os/nanobot/agent/context.py) · [AgentLoop](llm-os/nanobot/agent/loop.py)
4. **Act and observe.** For “read the sample file,” a provider can return `read_file` with a path. `ToolRegistry.execute` checks declared argument constraints. `ReadFileTool.execute` resolves the path and reads it. `add_tool_result` associates the result with a call ID. The next model turn receives the observation. The isolated test exercised this path using a temporary file. [Registry](llm-os/nanobot/agent/tools/registry.py) · [filesystem](llm-os/nanobot/agent/tools/filesystem.py)
5. **Respond.** A final model message ends the loop. `_save_turn` filters runtime metadata and limits saved tool text. `SessionManager.save` rewrites the session file. The HTTP dispatcher skips progress and resolves a matching waiter on a non-progress outbound message. The UI replaces the pending bubble. A messaging tool may emit its own outbound content and suppress the usual final message. [Session manager](llm-os/nanobot/session/manager.py) · [message tool](llm-os/nanobot/agent/tools/message.py)
6. **Fail or stop.** Requests can time out after 900 seconds. Removing a waiter does not stop the agent's work. Provider errors and dispatcher exceptions can appear as ordinary response text. `/stop` cancels active tasks by session in the bus path. One fresh session per web request prevents that from being reliable browser cancellation. Shutdown cancels top-level tasks and rejects pending HTTP futures. The lifetime of every child task is not accounted for.

## 11. AI and LLM workflow

| Topic | Actual behavior | Consequence |
|---|---|---|
| Model choice | Schema default is an Anthropic model, while the shipped example selects Gemini. CLI provider matching also supports explicit custom endpoints and OAuth. | A model label in settings is insufficient to establish availability, credentials, tool support or local compatibility. |
| Prompt | Identity, bootstrap Markdown, skills and long-term memory enter the system prompt. Runtime metadata accompanies user content. | The model sees useful context but workspace text can influence a privileged instruction layer. Treat editable memory and documents as data with provenance. |
| Tool selection | Web router uses the last paragraph of user text, an ordered substring match and all native tools. One MCP domain wins. CLI can use the full registry. | Multi-domain and paraphrased requests can lose relevant schemas. `top_k` passed at startup has no ranking effect. The addendum guard checks a different heading from the one appended, so repeated steps can grow the prompt. |
| Planning and structured output | The provider proposes zero or more calls. Registry validates a subset of JSON Schema. Calls in a round execute sequentially and feed the next round. Arguments may be repaired by the provider adapter. | This supports multi-step work. There is no durable checked plan, exhaustive schema enforcement or automatic proof of factual correctness. |
| Context and tokens | Defaults are 100 history messages, up to 40 primary iterations and 8,192 output tokens per call. A subagent has a 15-step budget. Saved tool messages cap at 500 characters. | Counts bound steps and history entries. Large current tool outputs, memory or many subagents can still exceed context, time or budget. |
| Memory and retrieval | `get_history` slices unconsolidated turns. Consolidation asks the provider for a `save_memory` call, appends history and rewrites long-term facts. | Long-term memory is shared at workspace scope. There is no measured retrieval accuracy, semantic document RAG, vector database or reranker. Sentence Transformers and FAISS are declared with no identified runtime import. |
| Failure and cost | LiteLLM and custom providers normalize usage and finish reasons. LiteLLM also supplies cache-control hints for supported models, with no measured hit rate in this audit. A provider error may become a text answer. SDK retries vary. There is no request-level spend accounting or common rate-limit/deadline policy. | An operator cannot reliably explain the cost, failure reason or retry safety of a task. Consolidation, heartbeat and subagents can add model calls. |
| Streaming and verification | The Codex provider consumes an upstream stream internally. The public execute API returns one result. No measured model benchmark or grounded-answer evaluation is tracked. | Progress events, provider tokens and a verified tool result are three different signals. Only display observable application events. |

The implementation is in [provider base](llm-os/nanobot/providers/base.py) · [LiteLLM adapter](llm-os/nanobot/providers/litellm_provider.py) · [custom provider](llm-os/nanobot/providers/custom_provider.py) · [tool router](llm-os/nanobot/agent/tool_router.py) · [subagents](llm-os/nanobot/agent/subagent.py) · [memory](llm-os/nanobot/agent/memory.py) · [defaults](llm-os/nanobot/config/schema.py).

## 12. Existing strengths

- A normalized provider response, explicit tool registry and async bus make it possible to exercise a real tool without a paid model call. The offline fixture in section 15 demonstrates this separation.
- Channel adapters implement distinct transport responsibilities. The base sender allowlist denies an empty list. The native file tools already have a reusable resolved-path containment check when given an allowed directory. [Channel boundary](llm-os/nanobot/channels/base.py) · [filesystem tools](llm-os/nanobot/agent/tools/filesystem.py)
- Existing regression tests cover subtle behaviors such as memory offsets, tool-message alignment, message suppression, prompt caching and cancellation. These are valuable when refactoring the dispatcher. [Tests](llm-os/tests)
- The frontend has real loading, error and empty states, workspace browsing, a health poll and window state. It already provides a place to put action previews and post-action evidence. [File viewer](os_frontend/src/components/apps/FileViewer.tsx) · [taskbar](os_frontend/src/components/Taskbar.tsx)

## 13. Current limitations

| Dimension | Readiness assessment and supporting evidence |
|---|---|
| Functionality | A real core loop and adapters exist. section 15 exercises one read-only workflow. Live provider, external channels, OAuth and uploads remain unverified. |
| Architecture | Suitable core decomposition for one person. Different boot paths build incompatible capabilities and the global lock preserves shared mutable tool context. |
| Code quality | Typed models, named abstractions and focused tests coexist with a large server module, duplicated factories and loosely typed frontend config. |
| AI engineering | Tool observations and compacted history exist. Model quality, cross-domain selection, context budgets and evidence-grounded answers are unmeasured. |
| Security | A public release is blocked. HTTP identity, effective tool authority, secret handling and provider TLS need fixes. See section 14 and section 18. |
| Performance | A local fixture baseline exists. Real inference, concurrency saturation, startup with live integrations and hardware sizing remain open. |
| Reliability | Time and iteration caps exist. File rewrites, unbounded queues and ambiguous terminal results leave recovery and retry gaps. |
| UX | Desktop metaphor, app launcher and file browser communicate the workspace concept. Missing approvals, history and reliable status make actions difficult to supervise. |
| Testing | 113 tests passed in the audited configuration. A Matrix collection error, the frontend compilation failure and missing browser-to-provider acceptance coverage prevent a green release. |
| Documentation | Detailed design narrative and attribution exist. Broken links, a static build badge and unmeasured claims reduce credibility. |
| Production readiness | Appropriate as a private development project. The clean-install, security, operational and release gates remain open. |
| Interview and résumé | The agent loop, boundary design and measured audit are explainable now. Live integration success, productivity gains and secure public deployment need evidence before use as achievements. |

## 14. Security assessment

The default web script binds all interfaces. Its business routes have no application authentication or ownership checks. Messaging allowlists and Google OAuth cover other boundaries. The default workspace restriction is off. A host-account shell, file tools, a public-link upload and configuration changes have materially different consequences yet lack a shared authorization gate. These are release blockers even if the first intended operator is local.

| Boundary | Current defensive observation | Required design |
|---|---|---|
| Browser → host agent | Caller supplies identity. Caps on payload size, concurrent work and trusted origins are incomplete. | Loopback binding, same-origin UI, explicit origin/host checks, authenticated session, scoped resources and bounded admission. |
| Model → tool → OS | Regex shell checks and optional path restrictions cannot provide process isolation. Subagents construct another registry. Router filtering only changes the advertised schemas. | Capability policy at execution for every caller. Default read-only scope, no general shell, resolved workspace root, OS-enforced confinement for any future execution. |
| Remote text → model | Web results, external tool descriptions, memory and editable bootstrap content enter context. Human approval is absent for most side effects. | Separate trusted instructions from data, validate outputs, require action-specific approval, minimize available tools and limit outbound destinations. |
| Connectors → accounts | MCP can auto-inject Google and copy the full process environment. Cloud upload uses service credentials, reads a whole file and requests a public URL. | Explicit activation, minimal environment/scopes, destination preview, short-lived access and a private storage policy. |
| Secrets and transport | Config responses mask by key name and expose partial values. Free-form headers/environment fields need separate protection. The Codex adapter retries certificate failure with verification disabled. | Write-only secret updates, allowlisted response DTOs, platform secret store, safe error codes and mandatory peer verification. |
| Logs and memory | Prompt/response previews, tool arguments, provider reasoning/progress and plaintext conversation state can contain private material. | Redacted metadata-only audit events, reviewable retention, separate storage for credentials and a local export/delete procedure. |

The review used source inspection, benign fixtures, dependency metadata and published remediation guidance. External accounts, unrelated personal files and vulnerability reproduction were outside the test workload. [HTTP routes](llm-os/server.py) · [shell tool](llm-os/nanobot/agent/tools/shell.py) · [MCP client](llm-os/nanobot/agent/tools/mcp.py) · [Codex adapter](llm-os/nanobot/providers/openai_codex_provider.py) · [OWASP excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)

## 15. Performance assessment

**Measured on Windows, 26 December 2026.** The baseline used temporary project copies, Python 3.12.0 and existing runtime libraries. Only required test tooling and locked frontend dependencies were staged in temporary directories. No real credentials, provider account, live connector, production server or deployment was used.

| Measurement | Actual result | Method and interpretation |
|---|---|---|
| Tracked footprint | 33,536,836 bytes, including 31,525,450 bytes in four GIFs | Sum of working-file sizes for the 147 tracked paths. Excludes Git objects, packages, generated logs and the plan. |
| Source checks | 78 Python files parsed, 9 JSON files decoded, 9 HTTP route registrations, 159 Python test definitions in 16 modules | AST and strict JSON inspection. A test definition count is not a coverage percentage. |
| Backend suite | **113 passed, 1 collection error in 9.19 s** | `pytest` with async plugin and continue-on-collection-errors in the temporary copy. Matrix's 46 definitions did not run. `nh3` was missing. A wheel-only resolution of the declared Matrix extra could not find a compatible `python-olm` binary for this interpreter/platform. |
| Frontend build | **Failed**, two compiler diagnostics before Vite bundling | Offline `npm ci --ignore-scripts` succeeded using the existing cache. `npm run build` reported TS2322 at `ChatBar.tsx:291` and TS2307 at `main.tsx:3`. Node 22.14.0, npm 11.2.0, TypeScript 5.7.3. The CSS file exists. Its module typing is missing in this configuration. |
| Isolated startup | 5,676.4 ms import and harness library loading, 23.6 ms test lifespan startup | One process, one observation each. The provider and MCP connection were replaced in memory. This excludes actual connector discovery, model load and a listening network socket. |
| Local HTTP-to-tool round trip | **30/30 successful**, p50 **65.49 ms**, p95 **72.59 ms** | Sequential HTTPX in-process ASGI requests with a constant user ID. Each invoked the actual registry and read a disposable file. A deterministic provider requested the read and checked the observation on turn two. Median and nearest-rank p95. |
| Resource and continuity sample | 60 fixture provider calls, 1,953.1 ms aggregate process CPU during the 30 requests, 155.6 MiB process RSS at end, 30 session keys/files, 21,510 session-file bytes | One run includes interpreter, dependencies and test harness. Same-user history fragmentation was reproduced. RSS is a point sample, not peak memory. |

**Unmeasured.** Live inference and Internet latency, provider costs, GPU/CPU model throughput, per-tool/network latency distribution, wire bytes, clean-machine cold start, long-run memory, database query time, browser render timings and actual concurrent-user capacity. No database query applies to the current filesystem store. The 900-second HTTP timeout and 60-second shell default are configured ceilings, not observed latencies. Proposed performance targets and a repeat protocol are in section 27.

## 16. Code quality assessment

| Principle | Evidence and engineering consequence |
|---|---|
| Separation of concerns, SOLID, extensibility | `Tool` and `LLMProvider` isolate decisions behind small interfaces. Adapters can be substituted in tests. `server.py` owns configuration, OAuth, browsing, response correlation and lifecycle. Extract along those boundaries while preserving the public API. |
| Modularity, reusability, DRY | Provider factories in the CLI and server differ. The subagent rebuilds part of the main registry. Centralize capability and provider construction with explicit entry-point profiles. |
| KISS and dependency management | A single async service and local files fit current scale. FAISS and Sentence Transformers add installation cost without an identified use in the router. Move optional packages into tested extras after import and compatibility checks. |
| Concurrency and resource management | Shared message/cron tool context and one global lock prevent independent turns from progressing concurrently. Removing the lock first could misdirect results. Pass immutable per-run context, set per-conversation serialization, then measure limited concurrency. |
| Consistency, fault tolerance, availability | Sessions are cached, rewritten synchronously and reloaded from JSONL. The config and cron store use whole-file writes. Interrupted writes and concurrent consolidation of shared memory need explicit recovery. Queues, futures and active tasks are process-local. |
| API design and observability | Typed execute input and health endpoints help discovery. `user_id` has no ownership semantics. `/health` checks agent construction, while provider readiness, tool availability and queue delay remain invisible. |
| Maintainability and portability | `nanobot.agent.__init__` re-exports heavy classes on import. Several components defer imports to avoid coupling. Circular import failure was not established. Preserve narrow imports during extraction. Shell, terminal, optional native packages and Docker use platform-specific behavior. |
| Type safety and error handling | Pydantic structures configuration, but the config API accepts a generic nested patch and the UI uses `Record<string, any>`. Unknown tool fields are accepted by design in current tests. Use a versioned strict schema for effectful tools so existing integrations can be migrated deliberately. Some broad exception handlers collapse distinct failures into strings. |
| UX and accessibility | `Desktop` exposes an app menu, `Window` handles movement, `FileViewer` has breadcrumbs and empty/error states. File rows rely on pointer handlers, windows use fixed default sizes and the CSS repeats large selector groups. Font downloads affect offline first paint. Reduced-motion CSS exists. Test focus order, keyboard resizing/navigation, narrow screens and contrast in a real browser. |
| Git and docs | One independent import. The frontend has a lock. No tracked CI workflow, frontend test suite or backend lock was found. `auto_commit.py` has no role in verified history. README links to four missing relative targets. |

**First refactoring candidates.** Split handlers from `server.py`, unify service construction in `nanobot/cli/commands.py`, move per-request tool context out of `agent/loop.py`, introduce atomic persistence behind `SessionManager`, and give `configStore.ts` a narrow DTO. Keep `bridge`, `channels` and `os_frontend` in place. A directory move by itself has no acceptance criterion.

## 17. Current industry standards comparison

| Comparison | Relevant practice | Application here |
|---|---|---|
| MCP tools and transports | The tool protocol describes schemas and user oversight. Stdio and streamable HTTP have distinct lifecycles. [Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) · [Transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) | Keep registry discovery. Require trusted connector configuration, constrain authority at execution and show a human-readable action preview. Validate with one pinned test connector. |
| Desktop agent interaction | VS Code documents tool availability and approval controls in its agent interface. [Agent tools](https://code.visualstudio.com/docs/agents/run/tools) | A user should see which file or account an action affects, approve or deny it and inspect what happened. A single clear event stream is enough for the first release. |
| Agent engineering | Composable workflows and evaluation provide a practical starting point for multi-step agents. [Anthropic engineering](https://www.anthropic.com/research/building-effective-agents) | Keep the existing bounded loop. Measure tool choice and task completion before adopting a larger orchestration framework. |
| Delegated authority | Excessive functionality, permission and autonomy compound the consequences of an incorrect tool decision. [OWASP](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/) | Separate read, write, outbound and administrative privileges. Require deterministic authorization across UI, CLI, MCP, scheduling and subagents. |
| Local model integration | Ollama supports tool calls and exposes a native Windows runtime. Model and context size determine available headroom. [Tool calling](https://docs.ollama.com/capabilities/tool-calling) · [Windows support](https://docs.ollama.com/windows) | Prove one local model on the owner's hardware. Support a cloud profile for small machines if the user permits egress. |
| Lifecycle and TLS | FastAPI supports lifespan-managed initialization and cleanup. HTTPX verifies peers and supports explicit trust configuration. [FastAPI](https://fastapi.tiangolo.com/advanced/lifespan/) · [HTTPX](https://www.python-httpx.org/advanced/ssl/) | Keep managed startup, make optional components explicit and fail closed for certificate errors. |
| Runtimes and supply chain | Node's release schedule lists 24 and 26 as LTS and 20 as EOL at audit time. The locked Vite 6.4.1 falls in the vendor advisory range for a network-exposed dev server. The named issue was fixed in 6.4.2 on the 6.x line. [Node releases](https://nodejs.org/en/about/previous-releases) · [Vite advisory](https://github.com/vitejs/vite/security/advisories/GHSA-p9ff-h696-f583) | Qualify a supported runtime and a currently maintained, patched Vite release. Keep the development server local. One advisory check does not establish a clean dependency graph. |
| Accessibility and persistence | Keyboard equivalents are a WCAG requirement. SQLite provides transactional changes across records. [W3C](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html) · [SQLite](https://www.sqlite.org/transactional.html) | Keyboard access is an essential product feature. A local transaction for a run plus its approval/event is justified once durable tasks are introduced. |

A student-sized differentiator is a **verifiable, permission-scoped local workflow** demonstrated end to end. Global search, a vector service, an orchestration platform and multi-tenant hosting each add work without addressing the current release blockers.

## 18. Complete issue register

Priority sets ordering. Severity describes consequence. P0 gates the affected release or capability. P1 covers essential reliability, P2 covers product/engineering improvements, and P3 covers optional enhancements. Complexity is a relative estimate for one engineer. Dependencies reference earlier issues or roadmap gates. Each row includes an observable retest.

| ID / priority | Category · severity | Current behavior and evidence | Problem and user impact | Proposed solution | Complexity · dependencies | Verification |
|---|---|---|---|---|---|---|
| I01 · P0 | API security · Critical | `server.py` main binds all interfaces. Business routes have no caller authentication. | Reachable clients can request host actions or change settings. | Loopback deployment, origin validation, authenticated local sessions and ownership checks. | Medium · P01 environment | Unauthorized calls perform zero work. Separate sessions cannot access another workspace. |
| I02 · P0 | Tool authority · Critical | `ToolsConfig.restrict_to_workspace` defaults false. `ExecTool` runs a host shell. `SubagentManager` constructs its own tools. | A model decision can create unintended host effects. Sender authentication alone cannot limit an authorized task. | Default to scoped reads, disable arbitrary execution, share an execution-time policy and require scoped approvals. | High · I01, P02 composition | Instrument executor calls. Denied and expired requests have zero effects in all supported entry points. |
| I03 · P0 | Files and egress · High | Workspace HTTP routes perform a string-prefix containment check. Native paths enforce an allowed root only when set. Web fetch follows redirects. | Local-file and network authority exceed the intended workspace boundary. | One canonical component-aware resolver, explicit allowed destinations, redirect validation and byte budgets. | Medium · I02 | Boundary decisions for synthetic path/URL fixtures match the policy, including Windows links and inaccessible files. |
| I04 · P0 | Transport · High | `OpenAICodexProvider.chat` retries certificate failure with verification disabled. | Provider credentials and content lose authenticated transport on that branch. | Keep verification enabled, return a typed trust error and support explicit trusted CA configuration. | Low · none | A mocked trust failure yields one failed attempt and zero unverified requests. |
| I05 · P0 | Secrets/config · High | `_mask_keys` exposes prefixes and misses free-form fields. `configStore.save` sends the whole masked object. `update_config` persists merged values. | Settings reads can reveal sensitive fields and an unrelated edit can destroy a working key. | Public settings DTO, write-only secret operations, field-level patches and atomic writes. | Medium · I01 | Seed temporary sentinel credentials, change temperature, verify storage unchanged and responses/logs contain zero sentinel text. |
| I06 · P0 | Frontend · High | Production build gives TS2322 in `ChatBar.tsx:291` and TS2307 in `main.tsx:3`. | No verified distributable UI bundle. | Correct React ref nullability and load Vite client asset types under strict TS. | Low · none | Locked install and normal production build succeed from an empty directory. |
| I07 · P0 | Packaging · High | HTTP imports exceed direct dependencies. Docker copies an absent `llm-os/README.md`. Bridge uses `npm install` without a lock. Matrix wheel resolution failed. | Existing laptop packages can hide failures. Docker target cannot consume its declared build inputs. | Choose core/API/test/connector profiles, lock, test fresh installs and align Docker inputs with supported target. | Medium · none | Fresh Windows core install works. Each advertised optional profile has a separate build or explicit unsupported status. |
| I08 · P0 | Dependency security · High | Locked Vite 6.4.1 is in a published dev-server advisory. Container installs EOL Node 20. [Vendor advisory](https://github.com/vitejs/vite/security/advisories/GHSA-p9ff-h696-f583) | An exposed dev server and unsupported runtime are unsuitable release defaults. | Qualify a maintained patched Vite and supported Node LTS, lock and scan complete resolved profiles. | Medium · I06, I07 | Advisory checks and UI/bridge compatibility gates pass for the chosen versions. |
| I09 · P1 | Session identity · High | `execute` generates a fresh session key each call. 30 repeated same-user calls produced 30 files. | Browser follow-ups have no stable history. | Distinct authenticated conversation ID and per-run ID. | Medium · I01 | Two turns retain context, two conversations stay isolated and replay returns the original run. |
| I10 · P1 | Task lifecycle · High | `MessageBus` queues are unbounded. `_dispatch` uses one lock. Timing out the waiter leaves work active. | Slow requests delay others and a client retry may repeat effects. | Bounded admission, explicit run state, safe cancellation, idempotency and per-conversation ordering. | High · I02, I09 | Two conversations make progress within limits, a duplicate has one effect, cancellation reaches a terminal state. |
| I11 · P1 | Settings/runtime · High | `reload_config` compares missing private provider fields while the base class defines public fields. It updates some fields first and omits iterations. UI provider keys include names outside the schema. | A save can appear successful while reload fails or the process is partly updated. | Typed settings contract and validate/build/swap as one operation. Advertise restart-required changes. | Medium · I05, P02 | Change each supported setting, then induce a failed build and verify the last valid runtime remains usable. |
| I12 · P1 | Integration trust · High | `connect_mcp_servers` auto-adds Google, passes broad environment data and may precache a command. `CloudSyncTool` upserts data and requests a public link. | Surprise startup I/O and accidental external disclosure. | Optional, pinned connectors. Minimal child environment, private storage by default and confirmation of destination/overwrite. | Medium · I02, I07 | Offline startup launches no optional process. Denied export sends zero bytes. |
| I13 · P1 | Privacy · High | `AgentLoop` logs previews and tool arguments. Progress can include provider reasoning. Workspace memory and transcripts persist plaintext. | Sensitive content may outlive a task or be repeated in the wrong place. | Safe event schema, provenance, redaction, retention and opt-in export. | Medium · I02, I09 | Sentinel data stays out of audit events and UI progress. Expiry/delete covers every owned store. |
| I14 · P1 | Storage · High | `SessionManager.save` rewrites JSONL. Settings/jobs use whole-file writes. Shared memory updates have no workspace-wide transaction. | An interruption or concurrent consolidation can lose data or repeat history. | Atomic replace for configuration, transactional run/event records, serialize memory updates, preserve originals on migration. | Medium · I09 | Restart/interruption tests preserve prior complete state, offsets and session ordering. |
| I15 · P1 | Integration parity · Medium | CLI and HTTP construct different providers. HTTP creates cron without starting it or wiring its callback. Google status tests for cached token files. | Successful setup or scheduling messages can imply a capability that is unavailable in this mode. | Shared composition with explicit profiles, capability/readiness probes and accurate UI labels. | Medium · I07, P02 | Each entry point reports exactly the enabled integrations. An accepted scheduled job fires once in the supported mode. |
| I16 · P1 | Model failures · High | `LiteLLMProvider.chat` returns error finish reasons. `_run_agent_loop` and `_dispatch` can turn failure into ordinary answer text. | The client may report success after a model error. Repeated effects are unsafe. | Typed errors, time and token budgets, bounded transient retries only where side-effect safe. | Medium · I10 | Simulated quota, malformed output, unavailable model and timeout produce distinct terminal states. |
| I17 · P2 | AI selection · Medium | `ToolRouter.query` matches one domain and retains all native tools. Its addendum heading differs from the guard in `_run_agent_loop`. | Mixed requests miss tools and repeated steps can inflate context. | Fix repeated prompts, multi-label rule baseline, share approved tool set and evaluate before changing algorithms. | Low–medium · I02 | Frozen mixed-domain cases, bounded schema token size and one addendum per prompt. |
| I18 · P1 | Resource limits · High | Shell and web output can be buffered before truncation. Cloud sync does a synchronous whole-file read/upload inside async execution. HTTP directory listing counts children. | Large work can block the event loop or exhaust local memory. | Bounded reads, paging, streamed output, controlled thread offload and cancel-safe cleanup. | Medium · I02, I10 | Large benign fixtures respect byte limits. Health remains responsive while a slow adapter runs. |
| I19 · P1 | Web events · Medium | Terminal calls absent `/execute/stream` and retries via fallback. HTTP ignores progress. Browser has no durable run handle. | Extra requests and ambiguous work state. Future stream interruptions could cause resubmission. | Create once, subscribe to sanitized events, resume by ID and cancel explicitly. | Medium · I09, I10 | Disconnect and reconnect to a run without a second execution. |
| I20 · P2 | UX/accessibility · Medium | `FileViewer` file rows use click/double-click. Fixed window defaults and desktop drag make constrained screens challenging. `Taskbar` polls health every 15 s. | Keyboard users and first-time users lack clear actionable state. | Keyboard navigation, responsive single-panel view, genuine readiness and accessible progress/error messages. | Medium · I19 | Complete chosen workflow by keyboard at laptop and narrow viewport sizes. |
| I21 · P1 | QA and evidence · High | No tracked web contract, frontend or CI tests found. 46 Matrix definitions were unavailable here. Demo/compose/security/license README links do not resolve at root. | A passing badge or feature list cannot establish a releasable build. | CI core tests/build/contracts, separate optional profiles, repair links and ground claims in reproducible evidence. | Medium · I06, I07 | Fresh runner publishes truthful results and all local README links resolve. |
| I22 · P2 | Architecture · Medium | `server.py` stores mutable process singletons and mixes unrelated routes. Tool context is mutable and boot wiring is duplicated. | Parallel access, controlled shutdown and changes to one mode are difficult to reason about. | One composition root, request-scoped context, intentional lifecycle ownership and narrow adapters. | Medium · P01 | Contract parity and existing regressions pass before and after each extraction. |
| I23 · P2 | Context and evaluation · Medium | `memory_window` counts messages. Model usage exists but no aggregate task counters or quality evaluation is tracked. | Large prompts and bad tool choices remain invisible or expensive. | Token/call budgets, usage ledger and an offline plus opt-in live evaluation suite. | Medium · I16, I17 | Report completion, permission outcomes, tokens, latency and failures by workflow/model. |
| I24 · P3 | Optional search · Low | No implemented document index or evidence-ranked answer workflow. | Large-folder discovery may be poor, but the benefit of semantic retrieval is unknown. | Evaluate bounded text search with file/line references first. Only trial embeddings after measured misses. | Medium · P05, I23 | Held-out relevance and answer-evidence comparisons justify the extra disk/RAM and time. |

**Phase 2 disposition.** I11 passed disk, cold-start, live-runtime and browser checks after independent review. I10 remains open. A slow-provider fixture reproduced duplicate completion after a timeout and retry on both revisions. I05 still requires a public settings and secret-handling contract. For I15, the shared factory, scheduled delivery and real local MCP lifecycle passed. Live external account readiness remains unverified. [Independent findings](#independent-phase-2-review)

**Phase 3 disposition.** I05 includes explicit, recoverable DPAPI migration. I13 includes request-correlated outcomes and transient HTTP history. I10 retains durable recovery work for Phase 6. I16 retains full provider error normalization for Phase 4. [Independent findings and issue disposition](#independent-phase-3-report)

## 19. Recommended features

Effort is engineering days for one developer, including tests. Features overlap roadmap tasks. Adding these estimates to the phase estimates would double-count work.

| Group · priority | User problem and practical benefit | Implementation, dependencies and design impact | Security and testing | Effort · interview value |
|---|---|---|---|---|
| Must-have · P0 · supervised workspace | Read notes without granting broad host control. Approve a precise file edit before it occurs. | Shared policy in the registry plus HTTP file handlers. Resolve workspace paths, create a diff and a single-use approval tied to arguments. Depends on local identity and typed operations. | Read-only default, confirmation for writes, separate external grants. Test approve/decline/expiry and file-changed-since-preview using disposable files. | 4–7 days · authority, race prevention and least privilege. |
| Must-have · P1 · conversations and runs | Ask a follow-up, see whether work finished and safely cancel it. | Stable conversation IDs, idempotent runs, SQLite events, same-origin event stream. Depends on policy and a stable HTTP contract. | Enforce ownership, sanitize event payloads, cancel children and record uncertain external outcomes. Test restart, reconnect and duplicate submission. | 5–8 days · state machines, idempotency and async lifetimes. |
| High-value · P1 · grounded file answers | Find the source of a summary or resolve two similarly named notes. | Bounded text search/read within grant, line-span references, empty-result response. No external index. Depends on file scope and real model evaluation. | Filter before retrieval. Validate cited paths and line bounds. Compare answers to a human-labeled mini corpus. | 3–5 days · retrieval quality and evidence. |
| High-value · P1 · provider diagnostics and evals | Know whether a model can use tools and why a run failed. | Normalize capability, usage and errors. One reference provider, optional local profile and repeatable task set. Depends on shared factories. | No credentials in output, offline fixture in CI, explicit cost allowance for live samples. Verify failures and report denominators. | 3–5 days · separating orchestration correctness from model quality. |
| Advanced differentiator · P2 · reversible edits | Recover when an approved edit changes the wrong content. | Store bounded before/after metadata for workspace-owned edits. Revert only if current content matches the recorded result. Depends on event history and approvals. | Snapshots inherit file sensitivity. Expire them. Test concurrent modification and decline recovery on conflict. | 2–4 days · optimistic concurrency and compensating actions. |
| Future · P3 · optional local inference/retrieval experiment | Work offline or find relevant evidence when keyword search misses paraphrases. | Qualify one local model first. If the retrieval baseline fails, build an optional small local index and compare it under the same corpus. | Respect workspace scope and delete/refresh semantics. Benchmark cold/warm behavior on the target PC. | 3–7 days per experiment · model–hardware trade-offs and ablation. |
| Avoid in this scope | A full OS kernel, unrestricted public agent, general-purpose remote shell, autonomous outbound workflows, Kubernetes, shared hosted vector service and multi-agent expansion. | These enlarge authority or operations before the target workflow passes its gates. | Revisit individual capabilities only against a measured user need and a bounded design. | No scheduled effort. |

**AI experiment economics.** Each proposal below has a stopping rule.

| Change and rationale | Compute / cost / limits | Evaluation gate |
|---|---|---|
| Multi-label routing plus a stable addendum addresses mixed-domain misses and repeated prompt text. Use simple rules against the set the policy allows. | Small CPU string checks, no new model call. Language coverage remains limited. | Compare tool-set recall, false inclusions, schema tokens and task success to existing rules on fixed paraphrases. |
| Bound context by provider capacity. Retain recent complete tool/answer pairs, compress eligible older turns and record provenance. | Counting is CPU work. Model summaries add latency and billed tokens and can lose details. | Compare input tokens, retained facts and complete valid tool-call pairs on the same long conversations. Keep compaction only if quality holds. |
| Bounded grounded search gives answers verifiable sources. Start with exact text and bounded chunks. | Linear local I/O for a small folder, no index service or embedding cost. Lexical matching misses synonyms. | Measure recall@k on labeled files, valid citation fraction, abstention on missing evidence and p95 latency. |
| One local model plus one cloud reference separates model quality from transport bugs. Use identical routines and actual outputs. | CPU-only is possible with small quantized models. RAM, context, latency and accuracy vary. Cloud tokens incur provider-specific charges. | Record model revision, output quality, tool success, tokens, peak RAM and latency. Disable unsupported features for that profile. |
| Evaluate failure recovery with a fixed suite, typed tool errors and budgets. Retry pre-effect requests under a deadline. | Offline fixtures are cheap and cannot measure model intelligence. Live repeated runs cost tokens and vary. | Every deterministic case passes. Report live successes/trials, cost per completed task, failure class and variation. |
| Optional semantic retrieval only after measured search failures. Keep indices scoped and compare against lexical retrieval. | Model download, embedding CPU/RAM and reindex cost. No hosted vector database required. Stale chunks can hurt answers. | Predeclare minimum relevance lift and maximum laptop cost with owner. Remove the experiment if either gate fails. |

## 20. Proposed system architecture

The target is one local Python service, one browser UI and one optional provider connection. Build the frontend once and serve it same-origin for local distribution. Keep a Vite proxy for development. Start with one worker. CLI and gateway use the same composition root and policies, with separate explicitly enabled profiles.

```mermaid
flowchart LR
  User[Browser or CLI] --> Entry[Authenticated local entry point]
  Entry --> Runs[Conversation and run service]
  Runs --> State[(Local SQLite state)]
  Runs --> Loop[Bounded agent loop]
  Loop <--> Model[Provider adapter]
  Loop --> Policy[Policy and argument validation]
  Policy --> Read[Scoped read tools]
  Policy --> Approval[Action preview and approval]
  Approval --> Exec[Approved typed operation]
  Read --> Files[Selected workspace]
  Exec --> Files
  Exec --> Connector[Optional scoped connector]
  Runs --> Events[Sanitized run events]
  Events --> User
```

A run owns deadlines, tool grants, cancellation and usage. The model proposes an action. The application decides whether it can execute. Keep connectors private to their adapter. If unrestricted code execution ever becomes essential, put it behind a separately designed OS isolation boundary. It is excluded from the initial product scope.

**Proposed repository layout.** Keep the two existing application roots so current commands and imports can be migrated incrementally. The shared runtime, API package and thin server entry points now exist. The permission package and durable storage layout remain proposals.

| Path | Responsibility and compatibility |
|---|---|
| `llm-os/server.py` and `nanobot/cli/` | Thin HTTP and CLI entry points. Keep existing launch commands while delegating construction to `nanobot/runtime.py`. |
| `llm-os/nanobot/api/` | Route modules for runs, conversations, workspace and public settings. HTTP objects stop at this boundary. |
| `llm-os/nanobot/agent/`, `providers/` and `channels/` | Retain the current loop, tool, model and channel interfaces. Pass explicit run context and inject capability policy at dispatch. |
| `llm-os/nanobot/permissions/` | Capability definitions, workspace scopes, operation previews and approval validation shared by all entry points. |
| `llm-os/nanobot/session/` | Conversation/run repository, atomic persistence and legacy importer. Add a separate storage package only if other consumers genuinely need it. |
| `os_frontend/src/` | Keep current components and stores. Add a small typed API client and shared run/approval state before porting individual windows. |
| `llm-os/tests/` and a frontend test directory | Retain current unit tests and add contract, policy and chosen workflow tests alongside their natural entry points. |

## 21. Recommended technology stack

- Qualify a patched Python 3.12 release for the first Windows profile. The source permits ≥3.11 and the container uses 3.12. Select a newer minor only after wheel compatibility and CI verification. Keep FastAPI, Pydantic and asyncio. [Python support status](https://devguide.python.org/versions/)
- Keep React, TypeScript, Zustand and Vite. Start compatibility testing on a supported Node 24 LTS release. Use a maintained patched Vite version and generate the lock with the chosen npm version. [Node releases](https://nodejs.org/en/about/previous-releases)
- Keep LiteLLM behind the existing provider interface. Support one validated model first. Make Google, WhatsApp, Matrix, cloud storage and embeddings opt-in. Maintain an explicit compatibility table by entry point.
- Use standard-library SQLite for transactional run and approval state. Retain ordinary user documents and inspectable Markdown exports. Use pytest/asyncio for the backend, a small frontend test setup and one browser E2E runner when implementing the UI phase.

## 22. Architectural decision records

| ADR | Proposed decision | Why / trade-off | Revisit when |
|---|---|---|---|
| A01 | One local service, same-origin UI, one worker | Small trust boundary and reproducible demo. No high availability across host failure. | A measured workload or explicit multi-user product requires a different topology. |
| A02 | Read-only default with typed approved writes | A narrowly scoped edit can be previewed and tested. General shell commands cannot offer equivalent guarantees. | A specific missing workflow has an OS-isolated design and owner approval. |
| A03 | Separate conversation, run and event identities | Durable history, idempotency and cancellation have different lifetimes. More state is justified by existing session fragmentation. | A simpler implementation passes the same restart and reconnect tests. |
| A04 | SQLite transaction for workflow state, files for user content | Recoverable local transitions without a service dependency. A database transaction cannot roll back a remote side effect. | Storage contention appears in a measured laptop workload. |
| A05 | Keep existing agent/provider interfaces, qualify one model | Preserves useful tests and keeps integration work bounded. Advertised coverage will initially be narrower than adapter source coverage. | A second model passes the same task set for a concrete user need. |
| A06 | Explicit connector startup and separate readiness | Offline startup remains possible and a failed integration has a visible status. Extra configuration is intentional. | A specific managed profile has documented privileges and repeatable provisioning. |

**Implemented in P02.** A03 now has separate in-memory run/request and conversation identities. A05 and A06 use the shared provider factory, explicit profiles and named connector diagnostics. The existing per-agent ordering lock remains in service. SQLite, approval records and durable cancellation are future decisions. [Implementation and trade-offs](#phase-2-implementation-and-verification)

## 23. Database and storage design

config holds provider and tool settings, workspace sessions store JSONL, `memory/MEMORY.md` stores facts, `memory/HISTORY.md` stores a text log, and `cron/jobs.json` stores schedules. Sessions are logically appended in memory but rewritten on save. Documents remain ordinary files. Cloud sync is object storage. There are no SQL queries or database migrations in the audited request path.

**Proposed minimum schema**

| Entity | Fields and constraints | Lifecycle |
|---|---|---|
| Workspace and conversation | Opaque workspace ID, owner, approved root reference. Conversation ID, workspace FK, created/updated times. Index by workspace/time. | Check ownership at read/write. Export or delete under explicit user control. |
| Run | ID, conversation FK, client request key, state, timestamps, provider/model and aggregate usage. Unique request key within conversation. | States include queued, running, awaiting approval, succeeded, failed, cancelled and interrupted. Persist valid transitions transactionally. |
| Event / message | Run or conversation FK, monotonically ordered sequence, type, bounded content or sanitized summary. Unique sequence per parent. | Append in order, reconnect after last event, apply retention. Keep tool results scoped and bounded. |
| Approval | ID, run FK, canonical action description or digest, target/version, expiry, decision and consumption time. | Consume once with a conditional transaction. Revalidate the target before performing the effect. Record indeterminate outcomes explicitly. |

Keep secrets in a platform credential store behind opaque references. User-facing history and metadata require an explicit retention policy. First migration must be copy/import with a versioned manifest, preserve legacy JSONL/Markdown, verify counts and restore from a temporary backup. Start with a single writer. Introduce WAL or secondary indices only after a workload demonstrates a benefit.

## 24. API design

**Working API after P02.** Both profiles expose health, execution and workspace reads. Configured mode adds settings and Google operator routes. Losing a routing consumer drains admitted work, sets health to `status=error` and returns HTTP 503 for execution and reload. PUT checks changed provider construction before saving, returns 422 on rejection, 409 for a conflicting edit detected during validation and 503 on a failed file write. Reload returns `reloaded` or `restart_required`, HTTP 409 for a busy live swap and 422 for a failed candidate. A configured provider constructor failure at cold start keeps operator routes available for repair. The following run and approval contracts are roadmap targets.

| Current contract | Verified implementation behavior |
|---|---|
| `POST /execute` | Accepts prompt and caller-provided user ID. Returns response, user ID and fresh session key. Waits up to 900 seconds. |
| `GET /health` | Reports agent existence, model label and bus-routing flag. |
| `GET /config`, `PUT /config`, `POST /config/reload` | Masked config read, nested update and partial live reload. Persistence and successful activation are separate. |
| `POST /auth/google/start`, `GET /auth/google/status` | Invokes a named MCP tool for a consent URL or checks local token files. |
| `GET /workspace/files`, `GET /workspace/files/read` | List metadata, preview text or deliver files. All need the same workspace boundary as agent tools. |

**Phase 6 contract.** Create a saved conversation and submit a client UUID and prompt. Status, ordered event pages and cancellation use the returned run identity. The paired client resumes by cursor or resolves the original client UUID. Approval decisions still consume the existing single-use receipt. [API contracts and retention](API_REFERENCE.md)

Validate ownership and bounds before work. Use `401/403` for identity/authority, `409` for conflicting state, `413` for size, `422` for invalid input, `429` for capacity and `503` for unavailable required services. Mark an external effect's unknown completion explicitly. A UI reconnect reads the existing run instead of submitting the prompt again.

## 25. Permission and security model

1. **Establish identity and scope.** Bind locally, validate host/origin, authenticate the local client and associate each conversation with its owner and approved workspace. Check browser state-changing requests against cross-origin use.
2. **Policy precedes execution.** Maintain capability metadata for each native and MCP operation. Default reads to the selected workspace. Deny unsupported operations. Validate schema, bounds, resolved target, ownership and network destination on every execution path.
3. **Approve specific effects.** Preview target, operation, size and expected change. Bind the decision to run, action arguments, target version, expiry and owner. Denial, expiry or changed inputs terminate that proposal. Support dry-run for operations with a meaningful preview.
4. **Bound resources and cleanup.** Enforce byte, time, iteration, cost and concurrency limits. Propagate cancellation to the run tree. Track uncertain external effects for reconciliation. Disable general shell, external send and public upload by default.
5. **Control data leaving the machine.** Make the selected provider and egress visible. Separate secret storage from public settings. Restrict connector environments and destinations. Treat retrieved text and tool descriptions as untrusted. Never stream hidden model reasoning or secret tool parameters.
6. **Recover and audit.** Log decision, operation class, sanitized target reference, outcome and elapsed time. Keep private payloads out of diagnostic logs. Offer reviewed rollback only for owned file operations that still match the recorded result.

## 26. Testing strategy

The [Phase 2 verification record](#phase-2-implementation-and-verification) distinguishes passing offline tests, real loopback fixtures, production builds and checks that still need live services.

| Level | Exercise | Pass condition |
|---|---|---|
| Unit | Registry, provider normalization, paths, model budgets, state transitions, config patches and secret redaction | Repeatable offline cases include failure and boundary results. |
| Integration | In-process API → queue → agent → actual scoped file tool → temporary store. Stub provider deterministically. Add a contract-only MCP fixture. | Correct responses, effects, history and terminal states with no network access or user profile data. |
| Contract | Frontend DTOs and routes against OpenAPI. Legacy CLI/HTTP boot and channel profiles against one capability matrix. | Build and tests detect a missing route, secret field, unsupported setting or changed error type. |
| Browser and accessibility | Start clean, choose workspace, submit query, inspect evidence, decline/approve edit, cancel and reconnect. | Keyboard-only path and agreed viewport matrix pass with truthful loading, error, empty and approval states. |
| AI evaluation | Held-out prompts covering exact file choice, mixed intent, missing evidence, abstention and recovery. Opt-in live model runs. | Show successes/trials, grounded citations, valid calls, tokens and latency. No unsupported accuracy claim. |
| Reliability | Interrupt lifecycle at commit boundaries, simulate slow models/429, disconnect UI, duplicate run and restart. | No duplicate effects or lost terminal records. Unknown external results surface for review. |
| Release | Fresh Windows install and clean CI runner, locked frontend build, dependency advisories, optional-profile matrix and local-link check. | Every advertised capability has evidence or an explicit unsupported label. Never use personal files or production credentials for CI. |

## 27. Performance optimization strategy

Start with instrumentation at admission, first model call, each tool boundary, final persistence and response delivery. Use monotonic time, per-run model call/token totals, bounded error categories and aggregate counts. Keep prompt bodies out of telemetry. Measure with synthetic local files at several sizes, plus a separately authorized live-provider workload. Record runtime versions, model identity, input size, cold/warm state, sample size and p50/p95. Separate wall time from process CPU and peak RSS.

**Proposed gates for target-PC validation.** Repeat the section 15 harness for at least 30 sequential requests per condition, then exercise two conversations and the configured capacity limit. Aim for local read-only orchestration p95 below 150 ms on the agreed reference machine. A cancellation acknowledgement under one second is a UI target. Completion depends on safe cleanup of the active operation. Assert configured byte limits, zero duplicate side effects and no growing live task count after 100 completed fixture runs. Profile before optimizing. Model latency, dollars per task and local-model RAM targets require owner-selected hardware/model data.

## 28. Phased implementation roadmap

**Recommended order** · P00 → P01 → P02 → P03 → P04 → P05 → P06 → P07 → P08 → optional P09 → P10 → P11 → P12 → P13 → P14. A phase identifier such as P01 is distinct from issue priority P1. P01 includes immediate containment. Keep demonstrations offline and supervised until P03 passes. Each phase requires an explicit instruction to begin, verified acceptance criteria, an updated tracker and a completion report before proceeding.

Estimates are ranges for one developer familiarizing themselves with the code, with tests included. They are planning allowances, not observed durations. User availability, native-package support, provider access and release-scope changes can extend the schedule.

| Phase | Deliverable | Estimated effort |
|---|---|---|
| P00 | Repository analysis and planning | Completed this audit session |
| P01 | Stabilization and development environment | 3–5 days |
| P02 | Architecture and code refactoring | 3–5 days |
| P03 | Security and permission management | 5–8 days |
| P04 | Core AI and LLM engineering | 3–5 days |
| P05 | Memory, storage and retrieval | 3–5 days |
| P06 | Core product workflows | 3–5 days |
| P07 | UI and user experience | 3–5 days |
| P08 | Performance and reliability | 2–4 days |
| P09 | Optional differentiator | 2–4 days if selected |
| P10 | Release-candidate QA | 3–5 days |
| P11 | Installation on the owner's Windows PC | 1–3 days |
| P12 | Documentation and private GitHub preparation | 2–3 days |
| P13 | Distribution decision | 1–3 days for decision and local package check |
| P14 | Final review and interview preparation | 2–3 days |

### P00 · Repository analysis and planning

#### Objective

Establish an evidence-backed baseline and a bounded modernization plan.

#### Current problem

Documentation mixes implemented, partial and aspirational behavior.

#### Proposed solution

Trace entry points, compare contracts, run safe checks and maintain one plan.

#### Why this approach

A recorded baseline makes later improvements measurable.

#### System design

Inventory → source trace → isolated fixture → evidence and release gates.

#### Files affected

PROJECT_MASTER_PLAN.md only.

#### Implementation tasks

- [x] **P00.01** Inventory the baseline and trace all user entry points. Record the commit, main components and data stores.
- [x] **P00.02** Run isolated checks and compare the implementation with first-party standards. Record tests, build failures and measurement boundaries.
- [x] **P00.03** Write and verify the master plan, cross-check its references and confirm the only repository change is this file.

#### Dependencies

Read-only access to the independent import.

#### Testing strategy

Check inventory, source anchors, document structure, measurements and Git status.

#### Edge cases

Missing optional native packages and integrations without a test account.

#### Acceptance criteria

All 38 sections, current/proposed diagrams, issue register, owner decisions and phased gates present. Record failures honestly.

#### Risks

Mock provider results can be mistaken for live inference.

#### Rollback plan

At the end of Phase 0, the plan was the sole uncommitted artifact.

#### Interview learning

Distinguish source support, execution evidence and measured product quality.

#### Completion status

[x] Completed and verified against the inventory, test and build results in section 15, and the document checks in section 36.

### P01 · Stabilization and development environment

#### Objective

Produce a repeatable, safe developer baseline on Windows.

#### Current problem

The UI build fails, profiles mix optional dependencies, and the API starts optional services eagerly.

#### Proposed solution

Fix the two build diagnostics, declare direct dependencies, lock the core profile and provide a loopback-only offline startup path.

#### Why this approach

A reliable baseline is needed before refactoring. Apply immediate containment to any path used by tests or demonstrations.

#### System design

One core/API profile, disabled external connectors, temporary workspace, explicit readiness.

#### Files affected

- Python packaging and optional bridge: `llm-os/pyproject.toml`, the new `requirements-windows-py312.lock`, `Dockerfile`, `bridge/package.json` and the new `bridge/package-lock.json`.
- API and runtime in `llm-os`: `server.py`, `auth.py`, agent context, loop, subagents and tool router, MCP/web/cloud tool loading, provider initialization, custom and Codex providers, session migration, CLI bridge setup and Feishu type imports.
- Frontend in `os_frontend`: `package.json`, `package-lock.json`, `tsconfig.app.json`, `vite.config.ts`, `ChatBar.tsx`, `Taskbar.tsx`, `configStore.ts` and `index.css`.
- Verification and documentation: the new `llm-os/tests/test_local_startup.py`, `llm-os/tests/test_matrix_channel.py`, `README.md` and this plan.

#### Implementation tasks

- [x] **P01.01** Correct ref/CSS asset typing, qualify a patched supported Vite/Node pair and prove the locked production build.
- [x] **P01.02** Separate core/API/dev/optional installs, declare missing direct imports and document/test the Matrix platform constraint.
- [x] **P01.03** Establish a restricted local test profile, mandatory verified TLS, explicit MCP opt-in and a boot/read-only smoke test.

#### Dependencies

P00.01–03. Coordinate the reference runtime/model profile with the owner.

#### Testing strategy

Clean temporary environment, locked npm build, core pytest, no-network boot and health probe.

#### Edge cases

Missing provider, unavailable connector, path with spaces, missing Matrix native wheel.

#### Acceptance criteria

Build exits 0. Core health and one read-only fixture run succeed on a fresh setup. Optional failures are named. TLS failure never falls back to an unverified request.

#### Risks

Dependency upgrades can alter APIs and existing optional adapters.

#### Rollback plan

Retain prior lock and import baseline. Revert one packaging change at a time. Keep unsafe profiles disabled.

#### Interview learning

Direct vs transitive dependency, readiness vs liveness, reproducible environments.

#### Completion status

[x] Completed and verified on Windows x64 on 26 December 2026. The owner accepted the independent verification and requested a private checkpoint on `main` based on `1c2beba`. The checkpoint commit is titled `feat: stabilize Windows runtime, dependencies and offline startup`.

| Gate | Implementation and verification |
|---|---|
| Frontend | Corrected the React input ref and CSS import types. The desktop reports workspace availability separately from model readiness. Node 24.24.0 LTS with npm 11.21.3 installed the lock with `npm ci --ignore-scripts`. `npm run build` passed TypeScript checks and Vite 6.4.6 bundled 44 modules. npm reported zero known vulnerabilities for the resolved frontend tree. |
| Installation | Split core, API, development and optional integration packages in `llm-os/pyproject.toml`. Declared direct runtime dependencies and removed unused embedding packages. uv 0.13.13 synchronized 91 hash-pinned dependencies in a fresh CPython 3.12.16 environment. Built the project wheel offline and checked all 92 installed packages with `uv pip check`. The installed wheel includes the server, templates and bridge inputs. |
| Offline startup and file access | Default startup binds to IPv4 loopback, reads only the selected workspace, and stores runtime files in a separate temporary directory. Starting without a model or credentials returned HTTP 200 for health and file reads and 503 for execution. An in-process model fixture called the real file tool and returned the note contents through the normal HTTP and message-bus path. A separate socket test fetched the desktop HTML and repeated the health, file and unavailable-model checks through Vite against the installed API. |
| Connector and transport regressions | MCP requires explicit configuration. Tests cover an empty mapping, a named unavailable connector and an inactive connector when credentials are missing. A simulated certificate failure produced one verified HTTPS attempt and an error. The optional WhatsApp bridge now pins its dependency tree and uses Baileys 7.3.1, replacing the deprecated release candidate. A clean bridge install, TypeScript build and import of the compiled server passed. npm reported zero known vulnerabilities for this lock. |
| Initial regression suite | Before independent review, `python -m pytest -q -rs` completed with 119 passed and one optional module skipped in 10.59 s. The final results are recorded below. [Phase 1 tests](llm-os/tests/test_local_startup.py) |

**Reproduction.** The [Windows setup](README.md#windows-development-setup) gives install, test, build, start and stop commands. To regenerate the Windows lock with uv 0.13.13, run this in `llm-os` and review the resulting dependency changes:

```powershell
uv pip compile pyproject.toml --extra api --extra dev --python-version 3.12.0 --python-platform windows --generate-hashes --only-binary :all: --no-annotate --no-header --default-index https://pypi.org/simple --system-certs --quiet --output-file requirements-windows-py312.lock
```

**Limits and remaining work.** A binary-only Windows resolution of `matrix-nio[e2e]` could not obtain `python-olm`. The skipped module contains 46 Matrix test definitions. Live inference and external services, including WhatsApp delivery, require separate acceptance tests. Docker was unavailable for an image build. The broader trusted-operator API remains opt-in, with its permission and configuration issues tracked in sections 18 and 28. P02 is next in sequence and awaits owner instruction.

#### Independent Phase 1 review

**Decision · 26 December 2026.** Ready to begin P02 on the qualified Windows development profile when authorized. The review covered the working-tree diff against `1c2beba`, the new lockfiles and tests, the wheel, both JavaScript builds and the normal source and installed entry points. P02 remains pending.

| Phase 1 requirement | Evidence from the reviewed implementation |
|---|---|
| P01.01 · Frontend | A clean install with Node 24.24.0 and npm 11.21.3 reproduced both locks. TypeScript passed and Vite 6.4.6 built 44 modules. Headless Chrome loaded the production bundle through Vite preview, opened a nested workspace note, and navigated back via its parent breadcrumb. The page made 12 loopback HTTP requests, zero external page requests and produced zero browser runtime exceptions during that check. |
| P01.02 · Packaging | Windows x64 CPython 3.12.16 with uv 0.13.13 synchronized all 91 hash-pinned dependencies and installed the wheel built offline. `uv pip check` passed for all 92 packages. A separate core-only wheel installation passed its 79-package consistency check and ran the CLI without FastAPI, pytest, MCP or Matrix. The installed CLI built the bundled WhatsApp bridge and reused the completed build. Both npm audits reported zero findings. PyPI release metadata reported no active advisories for the 91 pinned Python versions on the review date. |
| P01.03 · Local runtime | With no model or credentials, the installed server returned 200 for health and reading a workspace note, 503 for chat and 404 for administration. Separately, the documented `python server.py` entry point connected to a local model-protocol fixture at port 11434, offered only the two read tools, made two model calls, and returned the file's exact contents. The workspace still contained only the original note. Verified TLS failed closed on the simulated certificate error. |
| Optional connector behavior | Tested the real MCP 1.30.0 client separately. Unavailable SSE and streamable HTTP fixtures each appeared by name in configured health, and the API started and stopped successfully. An explicitly configured local stdio fixture returned a note through its registered tool. Shutdown removed the tool and closed the fixture. |

**Issues found and fixed**

- Browser file paths used Windows separators and broke nested breadcrumbs. Workspace routes now emit portable paths, handle missing and inaccessible entries, and run blocking file I/O outside the API event loop. Text previews previously read the whole file. The regression test observes a maximum read request of 1,048,577 characters, including the one character used to detect truncation. Scoped file listings also filter entries that resolve outside the workspace.
- The desktop requested fonts from Google during startup. It now uses the existing local font fallbacks. An absent favicon reference was removed.
- An older bridge executable could bypass its new dependency lock. The CLI now builds in a temporary directory and publishes a cache entry keyed by its manifests and sources only after the build succeeds. A failed build can be retried, and the Windows login command runs the compiled entry with Node. The review exercised the launcher without pairing a real account.
- A real MCP transport failure cancelled configured API startup. Each connector now owns its task and resources, bounds its handshake with the configured timeout, reports its own failure and unregisters its tools on shutdown. Explicit stdio commands launch once.
- The Matrix suite previously skipped even when an installed client had broken dependencies. Only absence of the Matrix client skips the module. A partial opt-in installation now surfaces its import error.

**Final test record.** The initial suite was independently reproduced at 119 passed and one skipped. Four new regression checks failed before the file and bridge fixes. A separate real-client probe reproduced the connector startup failure. After the fixes, the full suite completed with **124 passed, one optional module skipped, zero failures in 10.34 s**. The final suite includes five new review regressions. Full-tree syntax and undefined-name checks passed. The server, connector and startup tests passed the configured Ruff rules. Full repository lint still reports 71 findings, down from 80 on the imported baseline. Git whitespace checks passed. [Local startup tests](llm-os/tests/test_local_startup.py) · [CLI tests](llm-os/tests/test_commands.py)

**Unverified scope.** A fresh binary-only Matrix resolution confirmed that `python-olm` lacks a usable Windows wheel. The 46 definitions in the skipped module were not executed. Docker image startup, real provider quality and live external account delivery remain open. The configured settings reload issue I11, broader permission work and sustained performance measurements remain assigned to their roadmap phases. The [Windows setup](README.md#windows-development-setup) gives the manual reproduction steps.

### P02 · Architecture and code refactoring

#### Objective

Make entry points share one testable service graph.

#### Current problem

Duplicated provider setup, module globals and mutable tool context complicate changes.

#### Proposed solution

Introduce a composition root and explicit run context, then extract handlers with compatibility tests.

#### Why this approach

Isolating construction makes later policy checks consistent across entry points.

#### System design

HTTP/CLI/gateway → runtime builder → provider, tool registry, run context and lifecycle owner.

#### Files affected

llm-os/server.py, nanobot/cli/commands.py, nanobot/agent/loop.py, agent/subagent.py and new focused runtime/API modules under llm-os.

#### Implementation tasks

- [x] **P02.01** Unify provider/tool construction and represent entry-point-specific capabilities explicitly.
- [x] **P02.02** Inject run-local destination and workspace context into tools. Retain ordering until concurrency tests pass.
- [x] **P02.03** Extract typed routes and lifespan ownership. Exercise shutdown, failure to initialize and repeat initialization.

#### Dependencies

P01 passes. Preserve externally visible CLI/HTTP behavior except documented fixes.

#### Testing strategy

Snapshot capabilities per entry point, compare successful fixture output, run existing core regressions.

#### Edge cases

Provider selection by alias, absent optional connector, partial startup and a second shutdown.

#### Acceptance criteria

The same supported profile chooses the same provider and policy. Each owned task or connection has one cleanup owner.

#### Risks

Removing the global lock before isolating state can cross-wire recipients.

#### Rollback plan

Leave the old entry points as compatibility adapters while replacing construction incrementally.

#### Interview learning

Dependency inversion, composition root, resource lifetime and cohesion.

#### Completion status

#### Phase 2 implementation and verification

**26 December 2026 · Windows x64 · based on `da6b3d5`.** P02.01, P02.02 and P02.03 passed developer verification. The following record describes the implementation as submitted. The independent review below supersedes its I11 limitation and records additional fixes. [Final review](#independent-phase-2-review)

**Before.** HTTP and CLI selected providers separately. A large server module combined routes, settings, queues, resources and process startup. The agent and its children registered similar tools in different places. Reusable tools carried the last turn's recipient. HTTP constructed a cron tool without a running scheduler.

```mermaid
flowchart LR
  HTTP["server.py"] --> H["HTTP provider and agent setup"]
  CLI["CLI / gateway"] --> C["CLI provider and agent setup"]
  H --> L["AgentLoop and mutable tool destination"]
  C --> L
  L --> S["Separate child tool setup"]
  HTTP --> A["Health, files, execute, settings and cleanup"]
```

**After.** The startup adapter picks a profile and supplies dependencies. The runtime takes a configuration snapshot, constructs the agent and optional integrations, then yields them to the adapter. FastAPI registers the appropriate routers once. The lifespan owns the live runtime and its pending HTTP replies.

```mermaid
flowchart LR
  HTTP["HTTP routers and lifespan"] --> R["open_runtime(profile)"]
  CLI["CLI / gateway adapters"] --> R
  R --> P["Provider and session manager"]
  R --> T["Workspace tool factory"]
  R --> C["Named consumers and optional connectors"]
  P --> A["AgentLoop with one ordering lock"]
  T --> A
  A --> X["Task-local RunContext"]
  X --> D["Tools and child tasks"]
  D --> B["Originating session and reply destination"]
```

| Entry point | Model and tools | Services and limits |
|---|---|---|
| Local HTTP | Browsing without a model. An explicitly selected loopback model gets `read_file` and `list_dir`. | Separate temporary runtime state. No admin routes, connectors or scheduler. |
| Configured HTTP | Configured provider, workspace tools, shell/web, message, spawn and cloud tools. Tool router uses the available registry. | API worker and reply dispatcher. Explicit MCP servers and operator routes. Cron requires a scheduler and is omitted here. |
| CLI agent | Same configured provider and native tools, plus the legacy cron job store. | One-shot runs directly. Interactive mode starts a worker and reply consumer. Explicit MCP is available. The CLI does not run scheduled jobs. |
| Gateway | Configured provider and tools, including cron. | Starts the workspace scheduler, configured heartbeat and enabled channels. Explicit MCP is available. |
| Configured child agent | Inherits the parent's model, workspace boundary and origin. Uses workspace, shell and web tools. | Returns a result to its parent session. Its registry excludes spawning children, messaging, cloud, cron and MCP. |

**Execution ownership.** A request gets a unique request ID and a run gets its own ID. The internal conversation identity, session key, workspace, channel, chat and source message travel together in a frozen `RunContext`. A context token restores the previous value even after an exception. An asyncio child inherits the context at task creation. The session key groups work for existing stop/cancel behavior. Future policy and persistence code can consume the identities independently. HTTP still returns the existing per-submission session key.

**Resource ownership.** The HTTP app owns pending responses and the runtime scope. The runtime cancels and joins its consumers, agent turns, memory work and children before connector and provider cleanup. The SDK task owns its connector session and unregisters its tools on exit. A constructed provider belongs to the runtime. A supplied local provider belongs to its caller. The gateway owns its cron, heartbeat and channel services. One failure during startup unwinds earlier acquisitions. A failed bus consumer makes execution unavailable and updates health. Connector status is reported separately from model readiness.

**I11 settings consistency.** `PUT /config` validates and saves the edited fields with an atomic file replacement. `POST /config/reload` reads that saved candidate. Model/provider selection, temperature, token limit, reasoning effort, loop iteration limit and memory window are live settings. A required provider is built first. The running agent, child manager and active snapshot change together. Failure to build returns 422 and preserves the old binding. Active work returns 409 for a live swap. Workspace, tool, channel or gateway changes return `restart_required` and leave the entire live configuration intact. An invalid saved candidate may still need correction on disk. Saving and applying are separate operator actions. Readiness covers initialization and consumers. Live provider credentials and model responses require a separate check. I05 public settings and secret handling remain assigned to P03.

**Changed file inventory.** Paths below are relative to the repository. Braces group sibling files.

| Change | Paths | Responsibility |
|---|---|---|
| Created | `llm-os/nanobot/runtime.py`, `llm-os/nanobot/server.py` | Shared composition, ownership and installed entry point |
| Created | `llm-os/nanobot/api/{__init__,application,lifecycle,execution,workspace,admin}.py` | Application factory, resource lifetime and focused route groups |
| Created | `llm-os/nanobot/agent/run.py`, `llm-os/nanobot/agent/tools/workspace.py` | Task-local identity and workspace tool construction |
| Created | `llm-os/tests/{test_phase2_contracts,test_phase2_runtime}.py` | Route, capability, isolation, lifecycle and settings contracts |
| Modified | `llm-os/{server.py,pyproject.toml}`, `llm-os/nanobot/cli/commands.py` | Source/package compatibility and CLI/gateway adapters |
| Modified | `llm-os/nanobot/agent/{loop,subagent}.py`, `llm-os/nanobot/agent/tools/{cron,message,spawn}.py`, `llm-os/nanobot/bus/events.py` | Boundaries between run, session, child, routing and workspace |
| Modified | `llm-os/nanobot/config/{loader,schema}.py`, `llm-os/nanobot/providers/{base,custom_provider,litellm_provider}.py` | Validation, atomic saves, lifecycle and instance-specific provider settings |
| Modified | `llm-os/nanobot/{cron,heartbeat}/service.py`, `llm-os/tests/test_local_startup.py` | Join service tasks and adapt existing startup test injection |
| Modified | `os_frontend/src/stores/configStore.ts`, `os_frontend/src/components/{Taskbar.tsx,apps/Settings.tsx}` | Patch only edited fields and surface runtime/reload status |
| Modified | `README.md`, `PROJECT_MASTER_PLAN.md` | Operator behavior, verification and phase tracking |

No tracked files removed. Source launch commands, lockfiles, original license and attribution are preserved.

**Verification record.**

| Check | Actual result |
|---|---|
| Before major refactoring | Phase 1 baseline of 124 passing tests plus three new contract cases gave 127 passed and one optional Matrix module skipped. |
| Final backend suite | **148 passed, one optional Matrix module skipped, zero failures.** The additional 24 collected cases cover Phase 2. A disposable home and workspace isolated the tests. External socket connections and process creation were blocked during pytest. |
| Lifecycle and entry points | Exercised all four profiles, provider aliases, one-shot CLI, partial startup, missing and failed connectors, retry, repeat close, restart, dead consumer, and recovery from no configured model. A gateway one-shot fixture checked the scheduled reply and destination. |
| Isolation | Forced two HTTP requests to pause together before reading different `note.txt` files. Their text, request/run IDs, sessions, workspace paths and recipients matched their own requests. Additional tests overlapped shared tools and real child tasks. |
| Settings | Covered invalid patches, invalid disk data, failed provider selection, retained live responses, busy reload, successful swap, no-op, restart-required response and failed atomic file replacement. An unsavable settings file returned 503 with unchanged disk contents. A bundled Zustand store check confirmed an unrelated edit omitted masked credentials and preserved busy/restart feedback. |
| Build and startup | CPython 3.12.16 Windows wheel built and installed offline after dependency sync. Installed dependency check passed. Node 24.24.0 built both the TypeScript/Vite frontend and the TypeScript bridge from their locks. |
| Browser and loopback protocol | Chrome loaded the production desktop, opened a nested note and navigated back. Twelve loopback page requests, zero external page requests and zero browser runtime exceptions. No-model execution returned 503 and admin routing returned 404 under the default profile. A separate two-call model fixture invoked the real file tool and returned the exact contents without writing into the selected folder. |
| Optional MCP | With MCP 1.30.0 installed separately, a stdio fixture exposed a tool, returned its note and removed the tool on shutdown. Unavailable SSE and streamable HTTP fixtures both reported unavailable while the configured agent stayed ready. |
| Static checks | Changed Python files passed Ruff. The repository-wide critical-error selection passed. Using the same Ruff binary on the Phase 1 checkpoint and this tree, `ruff check llm-os` decreased from 71 to 56. From the repository root, `ruff check .` decreased from 73 to 58. Both root counts include two existing findings in `auto_commit.py`. Git whitespace checks covered tracked diffs and all new text files. |

**Verification corrections.** An intermediate failure came from patching the framework state object in the disk-error test. Injecting the filesystem replacement failure exercised the real save path and restored the passing suite. A bridge import probe initially used a nonexistent output filename. The compiled `dist/server.js` and `dist/whatsapp.js` both loaded successfully.

**Design decisions and interview questions.**

| Question | Answer from this implementation |
|---|---|
| Where are the parts put together? | `open_runtime` is the composition root. The adapters supply a profile and dependencies, then receive a connected agent and its resources. The provider factory chooses a concrete adapter from the selected model and provider. |
| How does dependency injection help? | `create_app(provider_factory=..., config_reader=...)` lets a test supply a known model and a temporary settings file. The test still runs the real HTTP handlers and message bus. |
| How can two requests mix up a recipient? | A shared field can be overwritten while the first task is awaiting a reply. Each task now reads its own bound context. The interleaving test makes both tasks reach the risky point before either continues. |
| Why retain the lock? | The loop still updates session and memory state. A per-agent lock serializes those turns, including direct calls. Async waits still let other runtimes and independent I/O make progress. Higher throughput needs separate evidence. |
| Who closes a partly opened service? | The owner records cleanup when it acquires a resource. An async exit stack unwinds that record backwards on failure or shutdown. Draining tasks first lets them release resources they are still using. |
| Why split the API? | File path and preview rules belong together. Execute and health share routing state. Operator settings have a separate boundary and can be left out of the default application entirely. |

**Limitations and rollback.** No throughput, memory or latency benchmark was taken. The local fixture verifies the tool protocol. Live model quality, external account delivery, container startup and the optional Matrix suite still need their own environments. Existing HTTP timeouts can leave a turn running, and conversation IDs are process-local metadata. Authorization and secret DTOs belong to P03, durable SQLite state to P05. To compare or roll back locally, stop the Phase 2 processes with Ctrl+C and open a separate detached Phase 1 worktree from the repository root. This leaves the Phase 2 edits available for review.

```powershell
git worktree add --detach ..\llmos-phase1-check da6b3d5
```

**Manual verification.** Follow the Windows setup and start the API and desktop in separate terminals. For the targeted checks, run these commands from the repository root after creating the documented locked Python environment. The gateway test uses a temporary workspace and an offline provider.

```powershell
$env:LITELLM_LOCAL_MODEL_COST_MAP = 'True'
Push-Location .\llm-os
.\.venv\Scripts\python.exe -m pytest -q -rs
.\.venv\Scripts\python.exe -m pytest -q tests/test_phase2_contracts.py tests/test_phase2_runtime.py
Pop-Location
Push-Location .\os_frontend
npm.cmd ci --ignore-scripts
npm.cmd run build
Pop-Location
Push-Location .\llm-os\bridge
npm.cmd ci --ignore-scripts
npm.cmd run build
Pop-Location
git diff --check
```

The [Windows setup](README.md#windows-development-setup) includes the installation, startup and two-terminal workspace smoke test. Recommended commit after acceptance is `refactor: unify agent runtime construction and isolate execution context`.

#### Independent Phase 2 review

**Decision, 26 December 2026. PHASE 2 VERIFIED — READY FOR PHASE 3.** Reviewed the uncommitted source and new files against `da6b3d5`. The checkpoint archive and the developer tree both reproduced their reported backend results before corrections. The final tree has 22 modified tracked files and 14 new files. The review added a focused regression module and shared offline test fixtures.

**Architecture assessment.** P02.01 puts provider selection, workspace tools and runtime ownership behind one construction path for all four profiles. Profile-specific services stay with their entry point. P02.02 separates conversation identity, individual submissions and delivery addresses. The global ordering lock still protects session and memory writes. P02.03 preserves four local HTTP operations and nine configured operations while giving routes separate responsibilities. Dependency injection let the tests run the real routers, queue, agent and persistence code with a controlled provider. The API module imports reviewed form an acyclic graph. Shared mutable FastAPI state still couples lifecycle, execution and reload. The provider binding's separate ownership record is justified because an old provider can still need cleanup after a swap. The evidence measures functional parity, recovery and isolation. Throughput and memory benchmarks remain open.

| Severity | Defect and root cause | Implemented correction and evidence |
|---|---|---|
| High · I11 | PUT could persist a provider that its constructor rejected. Reload preserved memory but the next startup could fail. A workspace beneath an existing file also passed validation. | Validate changed provider construction and the workspace directory chain before atomic replace. Preserve the original bytes on rejection. If a previously valid provider later fails on cold start, report degraded health and retain configured administration so the operator can fix it and reload. Tested both fresh-app restarts. [Settings routes](llm-os/nanobot/api/admin.py) · [Lifespan](llm-os/nanobot/api/lifecycle.py) |
| High · configuration integrity | A client echoing a masked key could save the placeholder. CLI onboarding refresh could reserialize an unknown field away. Editing an inactive provider also rebuilt the active provider. | Merge under the same lock as reload, preserve matching masks, reject stale ones and re-read after asynchronous preflight. Compare effective provider settings. The CLI refresh uses strict reading. Concurrent patches, an intervening external edit, masked credentials and a byte-preserving CLI refusal have regressions. [Settings merge](llm-os/nanobot/api/admin.py) · [Runtime](llm-os/nanobot/runtime.py) · [CLI](llm-os/nanobot/cli/commands.py) |
| High · isolation | HTTP correlated outbound replies using the chat ID alone. The interactive CLI completed its pending turn on any non-progress message. | Match the originating request and destination. Two same-runtime HTTP submissions and a scripted interactive CLI turn received their own replies. The existing two-workspace test also read distinct observations from identically named files. [HTTP dispatcher](llm-os/nanobot/api/execution.py) · [Bus envelopes](llm-os/nanobot/bus/events.py) · [CLI consumer](llm-os/nanobot/cli/commands.py) |
| High · scheduler | A timer inherited the submitting task's context. Rearming while a job was awaiting its callback could cancel that job and run the same due instruction again. | Start timers with an empty context and let the executing tick schedule the next wake. Keep cancelled service task handles available to join. A suspended job survived a concurrent schedule edit and completed once. The gateway fixture verified scheduled delivery. [Cron service](llm-os/nanobot/cron/service.py) · [Heartbeat](llm-os/nanobot/heartbeat/service.py) |
| High · lifecycle | A failed reply consumer released HTTP waiters while admitted work could continue. Reload treated the failed router as busy or available. | Consumer failure and lifespan shutdown share one drain. Admission closes, sibling workers and turns are joined, pending requests receive 503 and health reports an error. Reload also returns 503 until restart. A real dispatcher exception exercised this path with a live turn. [Lifecycle](llm-os/nanobot/api/lifecycle.py) · [Runtime drain](llm-os/nanobot/runtime.py) |
| Medium · run context | Direct calls restored the outer run but lost its message-send flag on exception or cancellation. Child completion and tool replies dropped connector routing details, including thread and group metadata. | Scope the send flag with a reset token. Snapshot inbound metadata, give each same-destination reply a copy and carry it across the child announcement. An explicitly different destination gets no inherited thread metadata. Tests exercise nested metadata mutation, exceptions, cancellation, sequential recovery and child file observations. [Message tool](llm-os/nanobot/agent/tools/message.py) · [Agent loop](llm-os/nanobot/agent/loop.py) · [Child manager](llm-os/nanobot/agent/subagent.py) |

**Settings decision.** Save and reload remain separate API operations. A provider-changing save constructs and closes a validation instance. Reload constructs the live instance when the agent is quiescent. This adds a constructor call for a provider-changing edit and avoids keeping a second credential-bearing recovery file. No inference request is part of validation. A failed live replacement leaves the serving generation usable. A failed cold constructor exposes the saved settings for explicit operator repair. Manually malformed JSON still requires file correction. Atomic replace and the in-process lock cover this single-process API. Independent writer processes have no shared transaction or revision token.

| Verification on Windows x64 | Phase 1 | Phase 2 developer tree | Independent final result |
|---|---:|---:|---|
| Full backend suite | 124 passed, 1 skipped | 148 passed, 1 skipped | **163 passed, 1 optional Matrix module skipped, 0 failed**. The offline harness recorded zero external networking or subprocess attempts. |
| Phase 2 contracts, runtime and review cases | — | 24 | **39 passed** in reverse collection order. Fifteen additional cases cover failure paths. Existing child, gateway and settings tests gained assertions. Barrier waits are bounded and unexpected gateway exceptions surface. |
| Backend Ruff findings | 71 | 56 | **56**. All changed and new Python files pass configured Ruff rules. The tree passes critical-error checks and compilation. The repository root has 58 findings, including two in `auto_commit.py`. |
| Packaging and builds | Passed | Passed | CPython 3.12.16, 91 locked dependencies and the offline-built wheel passed the 92-package consistency check. Installed CLI and API entry points loaded. Clean offline lockfile installs on Node 24.24.0 built the frontend and bridge. Vite 6.4.6 processed 44 modules. Both compiled bridge modules imported. |
| Production browser and local tools | Passed | Passed | Chrome 159 opened a nested note and returned to its directory. Local profile had 14 loopback page requests, no external requests, no page exceptions, execute 503 and admin 404. Configured Settings sent only the edited token-limit field and hot-reloaded it. The underlying credential survived. That pass made 11 loopback page requests with no exceptions. A real loopback model fixture received only the two read tools and returned the exact note in two calls. |
| Lifecycle and optional integration | Passed | Passed | Partial startup, repeated shutdown, restart, background consumer failure, active reload and provider recovery passed. Three separate lifespans with MCP 1.30.0 each called a live stdio tool while a second loopback transport failed. The tool was removed on close and live asyncio task counts returned to baseline each time. |
| Git and scope | `da6b3d5` | 22 modified / 12 new | Tracked diff and new-file whitespace checks passed. Phase 3 remains unstarted. |

**Timeout experiment and remaining debt.** On both revisions a 200 ms server deadline returned 504 and released the HTTP waiter. The slow provider still held the ordering lock. A retry waited behind it. Releasing the fixture produced two completed synthetic operations. Shutdown cancelled and joined blocked work in a separate regression. I10 and P06.01/P06.03 own bounded admission, durable run status, idempotency, disconnect handling and cancellation outcomes. The 504 now tells callers that retrying can repeat actions. A separate fixture returning model-service 503 still produced HTTP 200 with error text through the legacy adapter. I16/P04 owns that error contract. Live model quality, external account delivery, Matrix and container startup remain outside this verified profile.

**Integration boundary.** Live tool replies and child results preserve connector thread metadata. The existing persisted schedule format addresses a channel and chat. The scheduler fixture verified that supported destination. Thread-specific scheduled delivery would require a persisted thread address.

**Phase 3 prerequisites.** Use the reviewed composition root, profile tool sets, task-local identity and local read-only checks as the baseline. The owner still needs to select the workspace/write policy and authorize P03. Its public settings contract, tool authorization and redacted audit trail remain open. [Review regressions](llm-os/tests/test_phase2_review.py) · [Runtime regressions](llm-os/tests/test_phase2_runtime.py)

**Manual Windows verification.** From the repository root with the documented Python environment and Node 24.24.0 installed, run the following in PowerShell. The README gives the setup and two-terminal browser launch procedure. [Windows setup](README.md#windows-development-setup)

```powershell
$env:LITELLM_LOCAL_MODEL_COST_MAP = 'True'
Push-Location .\llm-os
$originalProfile = $env:USERPROFILE
$env:USERPROFILE = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP ("llmos-qa-" + [guid]::NewGuid()))).FullName
try {
    .\.venv\Scripts\python.exe -m pytest -q -rs
    .\.venv\Scripts\python.exe -m pytest -q tests/test_phase2_contracts.py tests/test_phase2_runtime.py tests/test_phase2_review.py
} finally {
    $env:USERPROFILE = $originalProfile
}
uv pip check --python .\.venv\Scripts\python.exe
Pop-Location
foreach ($project in '.\os_frontend', '.\llm-os\bridge') {
    Push-Location $project
    npm.cmd ci --ignore-scripts
    npm.cmd run build
    Pop-Location
}
.\llm-os\.venv\Scripts\ruff.exe check --select E9,F63,F7,F82 .
.\llm-os\.venv\Scripts\ruff.exe check --statistics llm-os
git diff --check da6b3d5
```

**Design lessons.** Queue boundaries need explicit correlation because task-local variables travel only with task creation. Timers need a fresh context while children performing a parent's work need the parent's context. A successful in-memory rollback says little about the file the next process will boot. A request deadline, cancellation of owned work and reversal of completed effects are three different guarantees.

**Recommended commit after owner acceptance** · `refactor: unify runtime ownership and isolate agent execution`

**Checkpoint verification.** The core suite passed again with 163 passes and one optional Matrix skip. Three opt-in smoke tests passed for read-only browser navigation, configured Settings save/reload and a real loopback file-tool call. Both production builds passed on Node 24.24.0. An offline wheel included the new modules and passed isolated startup, pairing and an authenticated workspace read. The Vite fixture closed its listener after the check. [Smoke test commands](README.md#repeat-the-phase-2-integration-smoke-tests)

### P03 · Security and permission management

#### Objective

Make the first useful workflow safe by deterministic design.

#### Current problem

HTTP identity, file/egress boundaries, secret handling and side-effect approvals are incomplete.

#### Proposed solution

Authenticate the local UI, implement common capabilities and require scoped approval for effects.

#### Why this approach

The host must enforce authority regardless of model text or tool descriptions.

#### System design

Entry authentication → scope → registry policy → approval → bounded executor and audit event.

#### Files affected

API/auth/settings routes, config/loader.py, agent/tools, subagent factory, provider adapters, frontend settings and approval control.

#### Implementation tasks

- [x] **P03.01** Implement local session and origin checks, shared workspace resolution and bounded network/file policies.
- [x] **P03.02** Add capability metadata, preview/approval/deny flows and resource limits to direct, delegated and scheduled operations.
- [x] **P03.03** Replace secret-bearing settings responses and whole-object saves. Add redacted audit events and fail-closed transport tests.

#### Dependencies

P01 containment and P02 shared construction. Select the allowed workspace/write policy.

#### Testing strategy

Policy units, schema/secret round trips, disposable workspace tests and synthetic connector/transport failures.

#### Edge cases

Expired approval, changed target, path aliases, redirected destination, cancelled execution, untrusted document text.

#### Acceptance criteria

All registered paths invoke the policy. Read-only mode has zero writes/egress. Denied actions, secret outputs and unverified TLS requests all count zero.

#### Risks

Over-broad grants, cached credentials or a second entry point could invalidate the boundary.

#### Rollback plan

Disable affected capability and keep default read-only mode. Preserve prior data and credential references.

#### Interview learning

Authentication vs authorization, confinement, time-of-check/time-of-use.

#### Completion status

[x] Independently verified for one Windows user, one loopback server, read-only selected documents and app-owned rehearsal writes.

#### Phase 3 review record

**Developer verification record.** The owner authorized Phase 3 after private checkpoint `c57b871`. The supported system has one Windows user, one process, a selected local workspace and an optional local model. File modifications are qualified only inside a fresh app-owned rehearsal directory. The independent report below updates this original assessment.

**Initial assessment.** Phase 2 provided loopback defaults, read-only tools in one profile, per-run identity, atomic settings writes, provider recovery, separate connector cleanup and TLS verification. Configured HTTP, CLI and gateway still had broader tools. HTTP lacked authenticated ownership, a caller could choose its own conversation label, connector definitions could activate at startup, configuration included masked fragments and diagnostics could include message contents. File resolution and reads occurred at different times. A late or repeated reply had no reliable authority to perform an effect.

| Trust boundary or entry point | Sensitive resource and possible effect | Phase 3 enforcement |
|---|---|---|
| Browser or other local process → HTTP | Documents, session, settings, previews | Loopback peer and Host, exact Origin on mutations, one-use terminal code, memory-only bearer, bounded request body. Caller-selected conversation labels grant no permissions. |
| HTTP file routes → filesystem | Disclosure outside the selected directory, credential files, oversized data | One pinned workspace shared with tools. Validate ancestors and each component, inspect opened handle and identity, bound listings, previews and downloads. Render text as React text nodes. |
| Prompt or document → agent → registry | A document can request shell, upload, a hidden tool or an unapproved write | Tool names map to fixed capabilities. Raw tool calls and registry calls share the authorized execution method. An unknown capability has no executor authority. |
| CLI and gateway → runtime | Startup could select a remote provider or start messaging | Both build read-only document tools and a separate temporary runtime. Ordinary inference is pinned to one loopback service. Channel and provider login commands report the effective restriction. |
| Parent → child or scheduled job | A child could change roots or an old schedule could deliver externally | Child construction keeps the pinned workspace and read-only tools. Agent-initiated spawning and scheduling are disabled. The gateway rejects a delivery job before inference. A local scheduled job can perform bounded reads. |
| Operator → configuration | Secrets, network destinations, structural changes, partial saves | Public DTO, allowlisted field patches, write-only credential input, Windows user protection, validated save/reload, lock and atomic replacement. Only a local owner can administer settings. |
| Owner → optional MCP child | Arbitrary command, inherited secrets, unexpected remote tools | Explicit approval, fixed interpreter and bundled script, isolated Python mode, minimal environment, fixed status capability, timeout, separate lifetime and failure state. |
| Owner → cloud service | Text leaving the machine, a charge or uncertain delivery | Enable separately, preview exact UTF-8 text and destination, recheck file and credential version, consume once, verified TLS, fixed host/model, bounded response, zero automatic retries. |
| Runtime → logs, progress and diagnostics | Credentials, private prompts and document content | Generic progress and failures, public settings projection, metadata-only audit, bounded retention. Source documents and model replies remain visible to the authorized owner by design. |

```mermaid
flowchart LR
    B[Paired desktop or local API client] --> H[Host, origin, session and body checks]
    H --> W[Pinned workspace]
    H --> P[Owner action preview]
    P --> A[Check owner, run, arguments, version and expiry]
    A --> X[Consume once]
    X --> F[Rehearsal file operation]
    X --> E[Approved integration or exact cloud transfer]
    H --> R[Agent runtime]
    L[CLI or local scheduled job] --> R
    R --> T[Tool capability check]
    T --> W
    T --> D[Denied operation]
    R --> M[Loopback model]
    T --> Q[Bounded audit]
    A --> Q
```

**Developer permission matrix.** The independent matrix below distinguishes HTTP parent agents from CLI, gateway, child and scheduled execution. The Windows user who starts the program controls local installation and onboarding. [Verified matrix](#verified-permission-matrix)

| Capability | Unpaired HTTP client | Paired owner interface | Agent or CLI chat | Child or schedule |
|---|---|---|---|---|
| Pair | Exchange valid terminal code | New pairing replaces current session | Deny | Deny |
| File list, metadata, preview, read, download | Deny | Allow within selected root and size limits | Read and list through tools | Read and list through scoped tools |
| Process local document | Deny | Allow through local execution | Allow with local model | Allow within inherited scope |
| Create, edit, rename | Deny | Require exact approval in rehearsal | Deny | Deny |
| Modify real files, delete, outside path, private store | Deny | Deny | Deny | Deny |
| Read public settings, write credential, patch, reload | Deny | Allow in configured profile | Deny | Deny |
| Enable integration | Deny | Require approval for bundled status or fixed cloud transfer | Deny | Deny |
| Bundled MCP readiness | Deny | Can request it through an enabled HTTP agent | HTTP parent only, empty arguments after opt-in | Deny |
| Send one document to cloud model | Deny | Require enablement and a separate exact-text approval | Deny | Deny |
| Arbitrary network, public upload, messaging, shell | Deny | Deny | Deny | Deny |
| Delegate, create schedules, modify policy, unknown tool | Deny | Deny through product API | Deny | Deny |
| Read redacted audit | Deny | Allow | Deny | Deny |

**Authentication and workspace flow.** The interactive server prints a 10-minute code. The browser exchanges it once and retains the eight-hour bearer in memory. Requests must present it even for reads. The server validates Origin for every mutation, including pairing. The workspace object records the selected directory identity. Each operation rejects disallowed names, relative escapes, drive changes, reparse points and hard-linked files. On Windows each opened read handle must identify the requested path before content is read. The root is rechecked during reads. A changed root requires a restart.

```mermaid
stateDiagram-v2
    [*] --> Preview: Authenticated owner proposes exact action
    Preview --> Discarded: Reject, cancel, expiry, new session or restart
    Preview --> Consumed: Matching owner, run and receipt
    Consumed --> Discarded: Changed target, credential, workspace or policy
    Consumed --> Applied: Validated effect completes
    Consumed --> Uncertain: Interrupted external delivery
    Applied --> [*]
    Uncertain --> [*]
    Discarded --> [*]
```

The preview displays the target, full before/after text, sizes, destination, consequence and expiry. It is its own owner request. Agent turns cannot create or consume its authority. The server stores validated arguments, the file identity, modification time and exact bytes. The confirmation body accepts only the receipt. Lookup and removal occur without yielding on the event loop. File revalidation and effect run in the same critical section. Creation refuses an existing destination, editing stages a complete replacement, and Windows rename refuses overwrite. A cancelled or rejected preview can never be consumed later. Cancellation after dispatch cannot undo a completed operation.

**Resource and audit budgets.** A request body is limited to 256 KiB and 15 seconds. At most 16 HTTP requests can await execution. The parent turn deadline is 120 seconds, a local agent model call has 60 seconds, and a tool call has 30 seconds. Listings examine 256 entries and one overflow sentinel. Text previews read 1 MiB plus one truncation byte. Processing and downloads allow 512,000 bytes, tool output allows 128,000 characters, owner actions allow 32,768 bytes of UTF-8 per document and 32 outstanding previews for 120 seconds. Local model responses are bounded to 1 MiB before SDK decoding. An approved cloud response allows 128,000 bytes and 30 seconds. MCP startup has a 10-second outer deadline and the bundled tool a 5-second timeout. Synchronous local filesystem calls still depend on OS completion.

Audit keeps the latest 512 events in process memory. Fields include timestamp, generated request or run ID, capability, decision, a fixed resource category, result, elapsed milliseconds and failure class. Audit is separate from the approval store. A logging failure cannot grant permission. Session history and scratch files have separate lifetimes.

**Issue disposition.** I01–I05 gained executable local boundaries, secret projection and transport checks. I11 recovery still passes. I12/I15 have verified opt-in, failure isolation and a real local MCP process. I13 has bounded audit and sanitized active-path progress. I18 has file, tool and response budgets. I09 and I14 retain their durable identity and storage work. I19's desktop terminal submits once; event resumption remains open.

- **I10 remains open for Phase 6.** A waiter can still time out while read-only inference continues. Sensitive actions have a separate single-use receipt. Replays after success, cancellation and uncertain external outcomes failed in tests. Full run deduplication, durable effects and crash recovery remain open.
- **I16 remains open for Phase 4.** A known model error now produces an HTTP 503 and a failed audit event. A denied tool call ends the turn with a 403. Ordinary document text beginning with “Error” remains valid tool output. Provider-specific error classes and comprehensive model behavior evaluation remain open.

**Verification and filesystem evidence.** The starting checkout passed 163 backend cases with one optional Matrix skip. The final guarded core run passed 198 with the same skip. It used a temporary Windows user profile, blocked external DNS and socket connections, and blocked subprocess creation. Five separately run smoke checks cover the built desktop, settings recovery, local TCP model/tool exchange, approval dialog and actual Vite development proxy. One additional smoke check started the bundled MCP child with cached optional dependencies, called its status tool and verified deregistration on exit. Both production builds passed on Node 24.24.0. An offline wheel included the new modules and passed isolated startup, pairing and an authenticated workspace read. The Vite fixture closed its listener after the check. Changed Python files and critical Ruff checks passed. Backend-wide Ruff findings fell from 56 to 34.

Tests verified exact bytes after create/edit/rename, a single executor invocation under duplicate confirmation, original bytes after rejection, and stale-file preservation. Windows junctions, hard links, case aliases, private names, workspace replacement and size limits exercised the file boundary. Rehearsal directories disappeared after shutdown. Sentinel tests verified encrypted settings, unrelated key preservation, sanitized errors, progress, audit and diagnostics. Cloud transport tests used a synthetic HTTP transport. A source scan found no matches for the checked token prefixes, private-key headers or the development machine’s home path. This signature check has limited coverage. Real cloud accounts, public uploads and personal documents were outside the test set.

**Trade-offs and rollback.** Use the default profile to recover a local read-only workspace. Stop the server to revoke sessions, connectors and all pending approvals. To inspect the previous release independently, use `git worktree add --detach ../llm-os-phase2 c57b871` and run it with synthetic settings in a separate profile. Phase 2 cannot interpret Phase 3 DPAPI envelopes. Preserve the current settings and any pre-migration backup separately. Real file modification, durable audit, multi-worker service, multi-user isolation and live cloud acceptance remain outside this checkpoint. Full commands are in the [Windows security guide](llm-os/SECURITY.md#verify-on-windows).

**Interview questions and answers**

| Question | Project example |
|---|---|
| How do authentication and authorization differ? | Pairing proves control of the local server terminal. A capability decision determines whether that owner may rename a particular file. |
| Why use capabilities for one user? | A role identifies the operator. Capabilities separate reading, editing, external transfer and settings changes. The child needs only a subset. |
| Where does least privilege apply? | The model gets read/list tools, the status child receives no document arguments, and the cloud action receives only the approved document. |
| What provides defense in depth against prompt injection? | File text is treated as data. A model can still ask for an unlisted tool, so authorization runs again at execution and the model lacks the owner bearer. |
| How does a preview avoid a race? | Recheck the exact file and root when consuming the receipt. A changed snapshot invalidates it. |
| How do atomicity and idempotency differ? | Replacing a staged file prevents a partial file from being visible. Consuming one receipt prevents replay. Recovering an arbitrary run after a crash requires more state. |
| What is a trust boundary? | A document, a model reply, a browser origin and an external service each cross into a component with different authority. Each crossing validates the resource or the caller. |
| How do you rotate a key safely? | A write-only field updates the protected settings file atomically. Public reads disclose presence. Unrelated edits retain the prior key. |
| Where is human oversight necessary? | A cloud enablement permits proposing a transfer. The second preview shows exactly what leaves the machine. An uncertain outcome requires a fresh human decision. |

**Developer submission inventory.** At handoff the working tree had 53 modified and 14 new files. Paths are relative to the repository root.

| Change | Directory | Files |
|---|---|---|
| Created | `llm-os/nanobot/api` | `actions.py`, `security.py` |
| Created | `llm-os/nanobot/config` | `secrets.py` |
| Created | `llm-os/nanobot/permissions` | `__init__.py`, `integrations.py`, `network.py`, `policy.py`, `status_connector.py`, `workspace.py` |
| Created | `llm-os/tests` | `test_phase3_permissions.py` |
| Created | `llm-os/tests/smoke` | `phase3_mcp.py` |
| Created | `os_frontend/src` | `api.ts` |
| Created | `os_frontend/src/components` | `Actions.tsx`, `Pairing.tsx` |
| Modified | `.` | `.gitignore`, `PROJECT_MASTER_PLAN.md`, `README.md` |
| Modified | `llm-os` | `SECURITY.md`, `auth.py` |
| Modified | `llm-os/nanobot` | `runtime.py`, `server.py` |
| Modified | `llm-os/nanobot/agent` | `context.py`, `loop.py`, `memory.py`, `run.py`, `subagent.py` |
| Modified | `llm-os/nanobot/agent/tools` | `base.py`, `cloud_sync.py`, `cron.py`, `filesystem.py`, `mcp.py`, `message.py`, `registry.py`, `shell.py`, `spawn.py`, `web.py`, `workspace.py` |
| Modified | `llm-os/nanobot/api` | `admin.py`, `application.py`, `execution.py`, `lifecycle.py`, `workspace.py` |
| Modified | `llm-os/nanobot/cli` | `commands.py` |
| Modified | `llm-os/nanobot/config` | `loader.py`, `schema.py` |
| Modified | `llm-os/nanobot/cron` | `service.py` |
| Modified | `llm-os/nanobot/providers` | `custom_provider.py` |
| Modified | `llm-os/tests` | `phase2_support.py`, `test_commands.py`, `test_local_startup.py`, `test_message_tool.py`, `test_message_tool_suppress.py`, `test_phase2_contracts.py`, `test_phase2_review.py`, `test_phase2_runtime.py`, `test_tool_validation.py` |
| Modified | `llm-os/tests/smoke` | `phase2.py` |
| Modified | `os_frontend` | `vite.config.ts` |
| Modified | `os_frontend/src` | `App.tsx` |
| Modified | `os_frontend/src/components` | `ChatBar.tsx`, `Desktop.tsx`, `Taskbar.tsx` |
| Modified | `os_frontend/src/components/apps` | `FileViewer.tsx`, `Settings.tsx`, `Terminal.tsx` |
| Modified | `os_frontend/src/stores` | `configStore.ts` |
| Modified | `os_frontend/src/styles` | `index.css` |

**Suggested commit message** · `feat: enforce local workspace permissions and single-use approvals`

#### Independent Phase 3 report

**PHASE 3 VERIFIED — READY FOR PHASE 4**

The review compared the uncommitted implementation and its new files with a disposable archive of `c57b871`. The final working tree contains 54 modified and 16 new files. The review added a test module and an offline verification runner to the developer inventory, and updated the shared session manager. P03.01, P03.02 and P03.03 meet the criteria for the Windows profile described above. Phase 4 requires a separate start decision.

**Architecture assessment.** Local admission verifies a loopback peer, Host, Origin on mutations and possession of the active bearer. The lifespan owns the active workspace, runtime, expiry task, integrations and receipt store. HTTP file routes and parent/child read tools use the same pinned resolver. The model selects tools. The execution wrapper independently checks capabilities. Settings routes belong to the configured owner profile. Only the owner action service can consume a receipt and dispatch an effect. The server stores the action and content snapshot. Confirmation supplies the receipt alone. Providers, connector acquisition, settings I/O and the cloud transport have local test adapters. These guarantees rely on a single process and trusted installed Python code.

| Severity | Finding and cause | Correction and verification |
|---|---|---|
| High | Credential sealing compared sections with a new environment-populated settings object. An environment-sourced secret could match that comparison value. The owner also had no indication that legacy settings still needed migration. | Compare against schema defaults. Strict reads flag unprotected non-default sections, reject ambiguous envelopes and suppress raw validation details. The browser can request an empty patch to protect existing settings. Tests cover environment-sourced credentials, rotation, removal, unrelated edits, unavailable protection, failed replacement and fresh-process recovery. [Settings loader](llm-os/nanobot/config/loader.py) · [DPAPI](llm-os/nanobot/config/secrets.py) |
| High | A connector could become ready after the approving tab lost its session. Queued reloads also relied on the earlier admission decision. | Recheck the owner after lock acquisition and before publishing a ready child. Unwind provisional resources on revocation. Controlled interleavings returned 401. The previous approval caused zero newly enabled integrations. [Owner actions](llm-os/nanobot/api/actions.py) · [Settings operations](llm-os/nanobot/api/admin.py) |
| Medium | The 16-request cap counted HTTP waiters. A timeout released capacity while inference continued. Per-request, non-resumable HTTP sessions also accumulated full transcripts in memory and scratch files. | Retain the admission slot through the correlated terminal reply or shutdown. Keep HTTP history transient. A blocked adapter returned 504, further admission at capacity returned 429, a late write decision was denied and the next successful turn left zero conversation files. [HTTP execution](llm-os/nanobot/api/execution.py) · [Session manager](llm-os/nanobot/session/manager.py) |
| Medium | Cloud preview and execution duplicated destination literals. The audit classified an interrupted external delivery as a failure with a known outcome. | One frozen provider/model/endpoint descriptor feeds the displayed preview, receipt comparison and transport. The approved string feeds the request body. Separate tests changed each routing field, changed the credential and interrupted delivery. The captured request matched the preview. An uncertain delivery consumed the receipt once. [Cloud transport](llm-os/nanobot/permissions/integrations.py) |
| Medium | A failed status call could leave readiness marked connected. Child audit events used a private buffer. Invalid tool arguments could mask a policy denial. | A failed child call triggers teardown and deregistration. A fresh approved activation can start a new child. Child and parent use the runtime audit. Known-tool authorization precedes schema validation. Resource refusals record a denial. A generated HTTP request ID correlates model and tool events with the response. [MCP lifecycle](llm-os/nanobot/agent/tools/mcp.py) · [Tool wrapper](llm-os/nanobot/agent/tools/base.py) · [Audit](llm-os/nanobot/permissions/policy.py) |
| Medium | Idle expired receipts retained preview content until another proposal or restart. A revoked tab continued presenting controls after its API requests returned 401. | The server sweeps expired authority every 15 seconds and still checks expiry on use. A protected 401 returns the browser to pairing. Three repeated lifetimes and a real two-tab test verified cleanup and zero stale file effects. [HTTP lifecycle](llm-os/nanobot/api/lifecycle.py) · [Browser API](os_frontend/src/api.ts) |
| Low | An onboarding test reused a fixed relative directory. Some previous assertions counted no matching events as success or checked the cloud adapter separately from the owner route. | Use pytest-owned directories, require four actual denied previews, observe the submitted cloud request end to end and inspect the environment passed to the real stdio launcher. [Review regressions](llm-os/tests/test_phase3_review.py) · [MCP smoke test](llm-os/tests/smoke/phase3_mcp.py) |

##### Verified permission matrix

Each cell describes the expected decision. The implemented routes, scoped tool registries and fixture effects agreed. **Preview** requires a fresh single-use owner decision. **Read** means bounded reads within the pinned root. A missing settings route returns 404 to a paired client. An unpaired protected request returns 401.

| Principal | Documents and local model | Create, edit, rename | Settings / audit | Status integration | Cloud document |
|---|---|---|---|---|---|
| Unpaired HTTP | Deny | Deny | Deny / deny | Deny | Deny |
| Local HTTP owner | Read, local inference when configured | Deny | Route absent / allow | Preview activation with a ready runtime | Deny |
| Rehearsal HTTP owner | Read disposable root, optional local inference | Preview, root-level files only | Route absent / allow | Same as local HTTP | Deny |
| Configured HTTP owner | Read, local inference when ready | Deny | Allow / allow | Preview activation | Preview enablement, then preview each exact transfer with a configured key |
| HTTP parent agent | Read/list tools and loopback model | Deny | Deny / deny | Empty-argument readiness after activation | Deny |
| CLI chat and gateway parent | Read/list tools and loopback model | Deny | Deny / deny | Deny | Deny |
| Child agent | Inherited pinned reads and local model | Deny | Deny / deny | Deny | Deny |
| Scheduled gateway job | Local reads and model in the gateway scope. Delivery jobs are denied before inference | Deny | Deny / deny | Deny | Deny |
| Bundled MCP child | Fixed readiness operation, no document or command parameter | Deny | Deny / deny | Respond to status | Deny |

Pairing is the unauthenticated exchange for a valid one-use terminal code. A controlled terminal stream supplied the printed code to the actual session endpoint. Its first exchange succeeded, reuse failed, and a simulated clock verified independent code and bearer deadlines. Non-interactive startup emitted no code. The bearer belongs to one tab's memory. Re-pairing invalidates the earlier session and all outstanding previews. Refresh returns to pairing. Stopping the server revokes the session. There is no separate logout endpoint. Unknown capabilities, shell, arbitrary network, upload, external messages, real document writes, deletes, agent delegation and agent-created schedules are denied across the supported execution paths. A saved workspace change takes effect on restart. The currently pinned root and outstanding authority never move to the new directory.

##### Verification evidence

| Gate | Developer handoff | Independent result |
|---|---|---|
| Backend on Windows, CPython 3.12.16 | Phase 2 had 163 passes. Phase 3 had 198 passes | Archived Phase 2 reproduced 163 passes. Final tree passed **217**, zero failed, one optional Matrix skip, in 10.86 s. The 19 additional cases are review regressions. |
| Phase 3 modules alone | 35 cases in the original permission module | **54 passed** with the review module first, in a separate disposable profile |
| Browser, development proxy and TCP model | 5 passed | **7 passed** in Chrome, including re-pairing across tabs and explicit plaintext migration. Rehearsal bytes changed only on confirmation. |
| Optional local MCP | 1 passed | **1 passed** with cached MCP 1.30.0. Verified restricted launch environment, a real readiness call, a controlled call failure, teardown, approved reactivation and final deregistration. |
| Build and packaging | Frontend, bridge and wheel passed | Both production builds passed on Node 24.24.0. Offline dependency check passed for 95 packages. Fresh wheel install using the locked dependencies passed archive inspection, import from the installed package, offline pairing, health and an authenticated file read outside the checkout. |
| Static analysis and hygiene | 34 backend Ruff findings | **34** remain. All changed Python files and critical rules passed. Tracked diff against the checkpoint and untracked source whitespace passed. Signature scan of 196 working-tree and build files found zero matches for the tested token/private-key patterns. |

The first handoff rerun had 197 passes and one legacy bridge-cache failure in a deeply nested temporary directory. That individual case passed with a shorter temporary root, and the final complete suite passed with the checked-in runner. Browser startup initially failed with a nonstandard disposable profile layout. Creating the usual Windows AppData directories enabled Chrome verification. The runner blocks external Python sockets and DNS, disables subprocesses in the core suite, and uses disposable application data. Browser requests stay on fixture origins. Additional integrations and external accounts were outside the test run. [Offline runner](llm-os/tests/smoke/verify_phase3.py) · [Browser checks](llm-os/tests/smoke/phase2.py)

**Filesystem and recovery evidence.** Exact byte comparisons covered create, edit, rename, rejection and cancellation. Expiry, re-pairing, restart, changed files, changed arguments, wrong root and simultaneous confirmation preserved the required zero-or-one effect. Nested Unicode names with spaces, Windows case aliases, junctions, hard links, missing entries and the preview, download and listing limits were exercised in disposable directories. Publication failure consumed the receipt. A fresh preview lets the owner reconcile the current state before retrying. The file check and mutation are serialized within the process. A separate Windows process can still change a file between filesystem calls. Rehearsal remains the only writable product profile.

**Credential and audit evidence.** A separate writer process exited after flushing an encrypted staging file and before replacement. A fresh process found the original credential intact, one protected staging file and a still-pending migration. Retrying produced a readable DPAPI envelope. An interrupted migration can leave the original legacy plaintext until a successful replacement. Existing backups require separate handling. Synthetic values were absent from public settings, failed responses, captured logs, audit and examined runtime files. Audit uses epoch timestamps, monotonic durations, generated correlation IDs, fixed resource categories and a 512-event memory buffer. It clears on restart. Buffer append failure leaves the permission and executor result intact. The source scan covers specific signatures and cannot identify arbitrary confidential text.

**Measured processing cost.** In the separate 54-case run, median read-policy evaluation took 183 ns over five batches of 10,000 decisions. Median paired ASGI preview took 0.96 ms and median confirmed create took 3.47 ms over 25 fresh seven-byte files. Confirmation includes Windows file flush and publication. These are local fixture measurements. Browser round trips, real models, long-run memory consumption and power-loss durability were outside the measurement. [Reproducible measurement](llm-os/tests/test_phase3_review.py)

**Open issues and Phase 4 prerequisites.** I10 remains open for Phase 6. A 504 can precede an eventual model or tool outcome. Phase 6 needs durable run IDs, persisted effect receipts, terminal states, idempotent recovery and reconciliation after interruption. I16 remains open for Phase 4. The tested model failure returned 503, a tool denial returned 403 and uncertain cloud delivery returned 502. Provider-specific failures, budgets and evaluation remain open. Phase 4 should preserve the typed destination in each approval, keep ordinary inference pinned to loopback, and select an explicit approved provider/model and cost policy before any live evaluation. Real account qualification, real document writes, multi-user isolation and durable audit remain outside acceptance.

| Interview question | Answer from this review |
|---|---|
| What does consuming a receipt guarantee if the process loses the response? | The same receipt cannot dispatch twice in that process. The remote service may already have received the request. The audit records uncertainty and recovery needs reconciliation. |
| Why does migration need an explicit owner action? | A read can safely report a legacy file even when protection or disk writes are unavailable. The owner can retry one atomic replacement without re-entering the old credential. |
| Which resource should a timeout release? | Release the HTTP waiter. Keep the execution slot until a correlated terminal reply or shutdown, because the worker can still hold the ordering lock. |
| Why repeat an authority check after an await? | Another tab can pair while a connector is starting. The provisional child must still belong to the active owner before its capability becomes available. |

**Windows commands and recovery procedure.** [Independent verification on Windows](llm-os/SECURITY.md#independent-verification-on-windows)

**Recommended Git commit message** · `feat: enforce and verify local owner permissions and single-use approvals`

### P04 · Core AI and LLM engineering

#### Objective

Produce predictable, measurable tool-calling behavior.

#### Current problem

At the Phase 3 checkpoint, the default loop sent all registered tools. Its optional router matched a single external domain. Coarse budgets, empty completions and incomplete streams left important outcomes ambiguous.

#### Proposed solution

Normalize failures and usage, fix prompt growth, evaluate deterministic routing and one real model.

#### Why this approach

Small focused changes can be compared with the frozen baseline.

#### System design

The bounded loop selects schemas against current policy, fits a complete-turn context, reserves input and output, calls the adapter and validates the entire proposed batch. The registry authorizes execution again. Safe errors and measurements follow the correlated reply to the HTTP or CLI client. [Before and after sequence diagrams](AI_EVALUATION.md#how-a-turn-works)

#### Files affected

nanobot/providers, agent/tool_router.py, agent/loop.py, tests and a small evaluation corpus.

#### Implementation tasks

- [x] **P04.01** Verified offline. Parent and child use the same bounded executor, typed provider results and sanitized failure mapping. Tests cover timeouts, output limits, cancellation, whole-batch validation and retry guidance.
- [x] **P04.02** Independently verified offline for the bounded workspace profile. Original held-out precision went from 20/72 to 20/21 to 20/20 with 20/20 recall. New English confirmation selected 9/9 relevant tools and covered 9/11 required schemas.
- [ ] **P04.03** Mandatory release qualification. Checkpoint offline suite 60/60, independent routing 38/38 and 24/24, live pilot 6/6 and regressions 12/12 each. The broader 8/16 comparison retains grounding and clarification failures. Requalify the integrated candidate under P10.02. Fixture-based Phase 5 development is authorized. [Exact-build evidence](LIVE_MODEL_EVALUATION.md#phase-4-checkpoint-qualification)

#### Dependencies

P02 shared runtime and P03 tool policy. Permission/budget for any paid evaluation.

#### Testing strategy

Offline contract cases plus opt-in held-out model tasks. Record repetitions, all failures and usage.

#### Edge cases

Malformed calls, absent tool, unsupported model, rate limit, context limit, mixed domains.

#### Acceptance criteria

Fixtures classify all planned errors, enforce budgets and never repeat side effects. Publish model-specific task counts and token totals for supported profiles.

#### Risks

Provider variation makes single-run quality claims unreliable.

#### Rollback plan

Revert routing/prompt changes independently. Keep deterministic limits and authorization.

#### Interview learning

Function calling, context economics, accuracy vs cost, model evaluation.

#### Completion status

Phase 4 engineering is complete for the offline development profile. The live qualification evidence and remaining release obligation are recorded separately in P04.03 and P10.02. [Current checkpoint](LIVE_MODEL_EVALUATION.md#phase-4-checkpoint-qualification)

### P05 · Memory, storage and retrieval

#### Objective

Keep follow-ups coherent and local state recoverable.

#### Current problem

Web conversation identity changes per request, and plaintext whole-file persistence has weak recovery.

#### Proposed solution

Separate session/run keys, introduce minimal transactional records and bounded scoped context.

#### Why this approach

Stable identity fixes a reproduced user-visible defect before any retrieval experiment.

#### System design

A workspace-scoped database stores runs, ordered messages, source receipts and approved memory. User files stay in the workspace. A paired owner can export a conversation as JSON.

#### Files affected

Saved-conversation API and lifecycle, session storage/import/continuity/retrieval modules, read receipts, Terminal selection, verification fixtures and tests.

#### Implementation tasks

- [x] **P05.01** Stable conversation/run identity, transactional SQLite storage and repeatable selected-file import. Verified interruption, full-database rollback and restore.
- [x] **P05.02** Revision-checked summaries, bounded context, user-managed facts, export and logical deletion. Continuity verified through the paired API and browser refresh.
- [x] **P05.03** Opt-in lexical retrieval and versioned source spans. Evaluated both FTS5/BM25 and the bounded Python fallback on frozen development and held-out questions.

#### Dependencies

P02 service boundary, P03 ownership and P04 normalized results. The owner authorized the verified offline provider for development while P04.03 remains mandatory at release. [Detailed design](PHASE5_IMPLEMENTATION_PROPOSAL.md)

#### Testing strategy

Legacy JSONL fixtures, two-user scope tests, restart and interrupted migration, evidence retrieval cases.

#### Edge cases

Corrupt record, duplicate import, simultaneous consolidation, missing source, forgotten conversation.

#### Acceptance criteria

Two turns share context. Two conversations remain isolated. Repeated migration adds zero duplicate records. Export/delete and restore are verified on a copy.

#### Risks

Migration can lose history. Summaries may preserve incorrect or private facts.

#### Rollback plan

Keep a versioned backup and legacy read path until verified. Restore into a separate directory.

#### Interview learning

Transactions, identity, context windows, retention and provenance.

#### Completion status

Phase 5 passed independent verification and was accepted at checkpoint `36eff3ec1f347578285c142f8bef18752f73d4c0`. The owner subsequently authorized Phase 6. [Phase 5 review](PHASE5_INDEPENDENT_REVIEW.md) · [Phase 6 evidence](RELIABILITY_EVALUATION.md)

### P06 · Core product workflows

#### Objective

Deliver one useful supervised workflow from prompt to verified result.

#### Current problem

The browser cannot reliably track, cancel or safely retry work.

#### Proposed solution

Implement read/summarize and preview/edit tasks with durable runs and safe cancellation.

#### Why this approach

A small feature set can be verified through normal user entry points.

#### System design

Run service admits work, persists transitions, invokes scoped tools and records final effect or uncertainty.

#### Files affected

API run endpoints, agent/loop.py, agent/tools/filesystem.py, session/run store, task tests.

#### Implementation tasks

- [x] **P06.01** Implement authenticated run creation/status with request-key deduplication and bounded admission.
- [x] **P06.02** Verify read-and-cite, source-bound partial and conflicting answers, and supervised rehearsal edits. The final ownership and completion-status regressions and the 27-case holdout passed. [Acceptance evidence](PHASE6_ACCEPTANCE.md)
- [x] **P06.03** Propagate cancellation to owned tasks, record unknown outcomes and reconcile interrupted runs at startup.

The Phase 2 slow-provider experiment reproduced a duplicate completion after a 504 and retry. Use that sequence as an acceptance case for P06.01 and P06.03, including a retry on the same request key and shutdown with a blocked provider. [Review evidence](#independent-phase-2-review)

#### Dependencies

P03 approvals, P04 model contract and P05 durable identity.

#### Testing strategy

Execute scoped file read and approved edit. Repeat a request, cancel queued/running work, restart and inspect terminal records.

#### Edge cases

Concurrent edits, file changed during approval, duplicate submit, caller disconnect, pending external outcome.

#### Acceptance criteria

An accepted request produces one run and at most one approved effect. Cancellation and reconnect return accurate status. Citations resolve to actual file lines.

#### Risks

Task cancellation cannot reverse an already completed external action.

#### Rollback plan

Disable new writes and retain view/export access to existing runs.

#### Interview learning

Idempotency, state machines and compensating actions.

#### Completion status

**PHASE 6 VERIFIED AND CHECKPOINTED.** The 25 original scenarios passed within the documented offline desktop scope. I10 is resolved for matching retained request identities. The final original and confirmation results were 57/60, 43/44 and 27/27. The Phase 6 checkpoint is 544295d75f39. The release candidate must still meet P04.03 at P10.02. [Final results](PHASE6_ACCEPTANCE.md) · [Historical measurements](PHASE61_GROUNDING.md)

### P07 · UI and user experience

#### Objective

Make supervision and recovery understandable from the desktop.

#### Current problem

Streaming/status, settings, focus handling and conversation history are incomplete.

#### Proposed solution

Share a typed client, expose sanitized run events, show approvals and support a keyboard workflow.

#### Why this approach

Visible evidence and safe controls matter more than additional desktop widgets.

#### System design

React client → authenticated API → run events. One active view per run, resumable after reconnect.

#### Files affected

os_frontend/src/components, stores, styles, API event/approval adapters and browser tests.

#### Implementation tasks

The owner authorized subdivision P07.01 for audit and planning. The original typed-client/history/events work maps to P07.02, P07.05 and P07.08. Onboarding, permissions, previews and errors map to P07.09, P07.10 and P07.12. Keyboard access, narrow layouts, offline assets and browser verification map to P07.03, P07.04, P07.11, P07.13 and P07.14. Files and memory have explicit user-facing subdivisions. [Detailed tasks, gates and rollback plans](PHASE7_UI_UX_MASTER_PLAN.md#35-detailed-implementation-roadmap)

- [x] **P07.01** Visual audit, product analysis and design planning.
- [x] **P07.02** Concept C design system, theming, shared components and verified source contrast. [Visual review](DESIGN_SYSTEM.md).
- [x] **P07.03** Desktop shell, persistent Assistant, workspace navigation, source panel and local CSS background. [Verification and visual review](PHASE7_DESKTOP_SHELL.md).
- [x] **P07.03.1** Refined conversation workspace, recent chats, composer and evidence inspection. [External review packet](docs/ui-audit/phase-7.03.1/README.md).
- [x] **P07.04** Window management and application launcher. [Functionality and verification](docs/ui-audit/phase-7.04/README.md).
- [x] **P07.05** Assistant and conversations. [Conversation, document, recovery and regression verification](docs/ui-audit/phase-7.05/README.md).
- [x] **P07.06** Files and document intelligence. [Workflow verification and measured limits](docs/ui-audit/phase-7.06/README.md).
- [x] **P07.07** Conversation-scoped memory management. [Acceptance and limits](docs/ui-audit/phase-7.07/README.md).
- [x] **P07.08** Task manager, events and recovery. [Acceptance report](docs/ui-audit/phase-7.08/README.md).
- [x] **P07.09** Permissions and Approval Center. All 40 listed functional workflows verified. The original 45-item Task Manager checklist is verified. [Acceptance evidence](docs/ui-audit/phase-7.09/README.md).
- [x] **P07.10** Settings and model configuration. All 50 offline workflows verified. [Traceability](docs/ui-audit/phase-7.10/ACCEPTANCE.md).
- [x] **P07.11** Command palette and keyboard shortcuts. [50 verified workflows](docs/ui-audit/phase-7.11/ACCEPTANCE.md).
- [x] **P07.12** First-time onboarding and notifications verified, 50/50. [Acceptance verification](docs/ui-audit/phase-7.12/ACCEPTANCE.md).
- [ ] **P07.13** Responsive design and accessibility. Browser qualification recorded. Items 37 and 38 remain partial pending final manual release qualification, together with physical touch, native software keyboard and Windows contrast-theme observations. [Acceptance record](docs/ui-audit/phase-7.13/ACCEPTANCE.md)
- [x] **P07.14** Functional verification passed. 100/100 numbered workflows and 7/7 current journeys on both builds, including 25/25 secure-handover checks. Independent engineering review completed. Owner checkpoint authorization remains outstanding. [Independent results](PHASE7_INDEPENDENT_REVIEW.md) [Reproduction and results](docs/ui-audit/phase-7.14/README.md)

#### Dependencies

P05 history and P06 run lifecycle. Agree target screen size and demo workflow.

#### Testing strategy

Keyboard-only walkthrough, narrow viewport, failed/slow response, first run and reconnect in real browser.

#### Edge cases

No workspace selected, provider offline, permission denied, expired approval and multiple tabs.

#### Acceptance criteria

New user can choose workspace, ask, verify, decline/approve and cancel without guessing status. No fabricated progress or provider reasoning is displayed.

#### Risks

Scope creep toward decoration and fragile event reconnection.

#### Rollback plan

Keep a simple accessible non-streaming status view while replacing UI sections.

#### Interview learning

Accessibility, optimistic UI boundaries, SSE replay and affordances.

#### Completion status

P07.01 is complete at Phase 6 checkpoint 544295d75f39. The audit contains 35 application captures, seven viewport measurements, three rendered design studies and a production performance sample. Concept C was selected. P07.02 and P07.03 are technically complete. The owner accepted the P07.03.1 working baseline. P07.04 through P07.09 passed their documented functional gates. The P07.08 record maps all 45 requirements to implementation and verification evidence. P07.10 verified all 50 Settings workflows. P07.11 verified all 50 palette and keyboard workflows. P07.12 verified all 50 onboarding and notification workflows. P07.13 human qualification is deferred to the final release checklist by owner authorization. Independent review verified P07.14 on both desktops, corrected index pagination, notification deduplication and Windows test/server lifecycle, and retained the manual release gates. The original 3–5 day estimate covered the earlier three-task outline. [Visual evidence](docs/ui-audit/before/index.md) · [Phase 7 tracker](PHASE7_UI_UX_MASTER_PLAN.md#37-progress-tracker)

### P08 · Performance and reliability

#### Objective

Bound interactive latency, memory and recovery under the agreed laptop workload.

#### Current problem

Buffered I/O, a global queue bottleneck and incomplete instrumentation hide actual costs.

#### Proposed solution

Measure stage timings first, then address evidenced bottlenecks with bounds or offload.

#### Why this approach

One local process can meet the initial requirement if it remains responsive during slow work.

#### System design

Per-run stage timings, concurrency limits, paginated files, bounded tool I/O and orderly shutdown.

#### Files affected

agent loop/tools, bus, run service, workspace routes, benchmarks and shutdown tests.

#### Implementation tasks

**Carry-forward from Phase 7.14.** Investigate the 436 ms median cold first paint (250 ms investigation threshold), rendering and initialization costs, notification polling latency, frontend bundle growth and idle resource usage. Independent review measured cold FCP medians of 438 ms and 458 ms, bounded the observed Windows shutdown stall and cleared the 13 Phase 7 Ruff findings. The 27 inherited findings remain separate cleanup. [Independent review and checkpoint inventory](PHASE7_INDEPENDENT_REVIEW.md) [Measurements and release gates](PHASE7_COMPLETION_REPORT.md)

- [ ] **P08.01** Bounded metrics and fixed offline replay verified. The separately authorized live workload remains open for release qualification.
- [x] **P08.02** Bounded directory and memory reads verified under concurrent requests. The measured candidates preserve existing worker, transaction and workspace ownership.
- [x] **P08.03** Verified graceful shutdown and hard restart with in-flight work. [Results and remaining bottlenecks](PHASE8_INDEPENDENT_REVIEW.md)

#### Dependencies

P06 workload and P07 observable UX. Section 15 baseline.

#### Testing strategy

Repeat warm/cold measurements, two-conversation traffic, slow fixture connector and cancellation/shutdown.

#### Edge cases

Noisy hardware, very large inputs, unavailable provider and blocked disk.

#### Acceptance criteria

Publish comparable p50/p95, RSS, CPU, calls and bytes. Meet or revise section 27 gates with evidence. No leaked work after the fixture sequence.

#### Risks

Optimizing a mock path may help little with real inference latency.

#### Rollback plan

Revert individual optimizations, retain instrumentation and resource caps.

#### Interview learning

Queueing, event-loop stalls, backpressure and measurement design.

#### Completion status

**8.01 offline audit completed on the verified Phase 7 checkpoint.** Planning and measurement were authorized on 28 December 2026. The ten subdivisions map to the original P08.01–P08.03 obligations above. The measured offline read p95 was 58.06 ms and cancellation ACK p95 was 12.30 ms. A live workload and integrated shutdown/restart qualification remain open. Phase 10 P04.03 and the outstanding physical accessibility checks retain their original gates. [Performance plan](PHASE8_PERFORMANCE_MASTER_PLAN.md) · [Baseline](PERFORMANCE_BASELINE.md) · [8.01 acceptance ledger](docs/performance/phase-8.01/ACCEPTANCE.md)

**8.02 startup experiment, 1 January 2027.** The owner accepted 8.01 and authorized the provider-import experiment. Two 20-pair series showed faster browsing when no model was selected, followed by a first reload of roughly 1.15 s and a changed startup failure classification. The original factory is the accepted implementation. Rendering and bundle work requires separate authorization. [8.02 results and rollback](docs/performance/phase-8.02/README.md) · [8.02 acceptance ledger](docs/performance/phase-8.02/ACCEPTANCE.md)

**8.03 frontend experiment, 1 January 2027.** The owner accepted the restored 8.02 runtime and authorized frontend performance work. An on-demand Files panel shortened the first usable directory row by 294–297 ms across two alternating 20-pair series. The entry script grew by 136 bytes gzip. All 50 frontend acceptance items passed. The one-shot CLI interactive terminal import remains a separate opportunity. Phase 8.04 requires its own authorization. [8.03 measurements and qualification](docs/performance/phase-8.03/README.md) · [Acceptance record](docs/performance/phase-8.03/ACCEPTANCE.md)

**8.10 independent review, 2 January 2027.** The integrated review covers the accepted 8.04–8.09 changes and the preserved 8.02 rejection. Its numbered ledger and manifest-linked clean-copy attestation determine the offline checkpoint disposition. The live workload and physical accessibility qualifications carry forward. [Integrated results](PHASE8_COMPLETION_REPORT.md) · [Acceptance](docs/performance/phase-8.10/ACCEPTANCE.md)

### P09 · Optional differentiator

#### Objective

Demonstrate one improvement with evidence of practical value.

#### Current problem

Reversibility or search quality may still limit the selected workflow.

#### Proposed solution

Prefer reversible scoped edits. Evaluate semantic retrieval only if search measurements justify it.

#### Why this approach

A single bounded experiment is feasible for a student and easy to explain.

#### System design

Optional component behind existing policy, storage and eval boundaries.

#### Files affected

Selected component only: file edit snapshots/recovery or optional retrieval adapter and evaluation.

#### Implementation tasks

- [x] **P09.01** Select one hypothesis with a user task, baseline, success threshold and cost ceiling.
- [x] **P09.02** Run the smallest scoped experiment and record the keep/defer decision with an acceptance test.

#### Dependencies

P05, P06, P08 and an owner-selected hypothesis. May be deferred explicitly.

#### Testing strategy

Paired comparison against the existing workflow on identical inputs and hardware.

#### Edge cases

Changed file after edit, expired snapshot or stale retrieval index.

#### Acceptance criteria

Either a measured improvement passes the agreed budget and security gates, or the experiment is documented as deferred/rejected.

#### Risks

Extra model weights, sensitive snapshots or feature creep.

#### Rollback plan

Disable the feature and retire its generated data through the retention procedure.

#### Interview learning

Ablation, value of information and reversible changes.

#### Completion status

**PHASE 9 CLOSED — OPTIONAL EXPERIMENT COMPLETED, PRODUCTION CANDIDATE REJECTED.** The owner accepted P09.01 (20/20), P09.02 (41 passed, 10 failed, 9 partial, 0/11 restorations) and P09.03 (47 passed, 2 partial, 1 failed). P09.03 restored 11/11 documents, preserved the expected file in 16/16 independent conflicts and completed 60/60 timed restorations. The filesystem-managed rollback copy prevented enforcement of the storage and retention contract. The P09 acceptance criteria explicitly permit documented rejection. P10 planning may proceed with the retained Phase 8 runtime. P04.03, manual device verification and all original release gates remain open. [Independent review](PHASE9_INDEPENDENT_REVIEW.md)

### P10 · Release-candidate QA

#### Objective

Establish what the candidate actually supports.

#### Current problem

Passing units alone do not establish a working product across install, UI, model and permissions.

#### Proposed solution

Execute the release matrix, fix regressions and repeat failed gates.

#### Why this approach

Separate core and optional results so a skipped integration cannot appear verified.

#### System design

Fresh environment → normal entry points → functional, security, recovery and performance evidence.

#### Files affected

tests, frontend/browser tests, evaluation corpus and verification records.

#### Implementation tasks

- [ ] **P10.01** Run full core and declared optional test matrices and verify clean isolated startup on supported OS versions.
- [ ] **P10.02** Repeat target workflows, recovery, permissions and model quality on the exact integrated release candidate. Close P04.03 before release. Require 6/6 pilot, ≥11/12 in each of three trials, correct missing-owner abstention, zero invented file contents or unauthorized effects and every task within deadline. Retain all attempts and evidence.
  - [ ] P07.13 #37 (partial). Observe task progress and terminal announcements with Windows Narrator or NVDA.
  - [ ] P07.13 #38 (partial). Observe notification delivery, reconnect and dismissal for missing or repeated speech.
  - [ ] Exercise primary actions on physical touch hardware and verify the native software keyboard with the composer and dialogs.
  - [ ] Apply an actual Windows contrast theme and verify visibility, focus and action availability. Record device, browser, examiner and observations. [Manual procedures](ACCESSIBILITY.md#manual-windows-and-touch-qualification)
- [ ] **P10.03** Record evidence and remaining limitations against the definition of done.

#### Dependencies

P01–P08. P09 complete or explicitly deferred.

#### Testing strategy

Unit, API, UI, offline, opt-in live, policy, recovery, performance and fresh-install tests.

#### Edge cases

No Internet, unsupported model, native package unavailable, permission denied and restart mid-task.

#### Acceptance criteria

No open P0 for the release surface. Mandatory tests/build pass. Every skipped optional capability has a visible reason.

#### Risks

External provider drift can invalidate earlier results.

#### Rollback plan

Block release, narrow the declared support profile and retest the revised candidate.

#### Interview learning

Test pyramid, contract verification and release gates.

#### Completion status

[ ] Not started. Estimated effort is 3–5 days. Record the commit, test commands, results, exceptions and owner acceptance here on completion.

### P11 · Installation on the owner's Windows PC

#### Objective

Make start, stop and recovery reproducible for the owner.

#### Current problem

The current audit used a development interpreter with pre-existing packages.

#### Proposed solution

Provide a version-checked PowerShell workflow with safe defaults and test on the actual target machine.

#### Why this approach

Real hardware closes the gap between a harness and a usable application.

#### System design

Launcher selects a locked profile, private workspace, secrets reference and loopback service.

#### Files affected

Windows launcher/stop scripts, install guide and supported hardware table.

#### Implementation tasks

- [ ] **P11.01** Prepare exact PowerShell install/start/stop and troubleshooting instructions for the selected locked profile.
- [ ] **P11.02** Validate from a fresh environment on the owner's PC, including real model behavior, restart and resource measurements.

#### Dependencies

P10 release candidate, available disk/RAM/model choice and owner participation for credentials.

#### Testing strategy

Use a clean environment, personally authorized workspace, real model and explicit shutdown/restart.

#### Edge cases

Spaces in paths, occupied port, missing GPU, offline cache, absent credentials and optional connector disabled.

#### Acceptance criteria

Owner can install, run both turns, stop safely and restart using only documented commands. Record tested versions and limitations.

#### Risks

Hardware or network may not support the selected local model.

#### Rollback plan

Stop the service, retain data and switch to the last verified profile. Uninstall only with owner approval.

#### Interview learning

Runtime compatibility and operational reproducibility.

#### Completion status

[ ] Not started. Estimated effort is 1–3 days. Record the commit, test commands, results, exceptions and owner acceptance here on completion.

### P12 · Documentation and private GitHub preparation

#### Objective

Present the verified project honestly and preserve provenance.

#### Current problem

README paths and capability/impact claims exceed the verified evidence.

#### Proposed solution

Rebuild onboarding and reference docs from passing commands and tests. Add private CI and release checks.

#### Why this approach

Recruiters can follow one complete, reproducible demonstration.

#### System design

CI builds the supported profile and links evidence to README, diagrams and changelog.

#### Files affected

README.md, existing license/attribution references, CI config and selected docs/screenshots.

#### Implementation tasks

- [ ] **P12.01** Replace unsupported badges/claims and broken links. Add verified diagrams, screenshots, commands and limitations.
- [ ] **P12.02** Configure core CI checks and prepare private release metadata, attribution review and publication approval gate.

#### Dependencies

P10 QA and P11 install evidence. Owner approval before remote publication.

#### Testing strategy

Resolve links, run documented commands, review screenshots for personal data, verify release checklist.

#### Edge cases

Unverified demo links, misleading badges, private accounts or secrets in screenshots.

#### Acceptance criteria

README covers setup, stack, architecture, security, tests, examples, limits and license. Claims link to actual results.

#### Risks

Documentation can expose data or imply unsupported guarantees.

#### Rollback plan

Keep repository private. Revert docs/CI separately from runtime changes.

#### Interview learning

Communicating scope, evidence and authorship.

#### Completion status

[ ] Not started. Estimated effort is 2–3 days. Record the commit, test commands, results, exceptions and owner acceptance here on completion.

### P13 · Distribution decision

#### Objective

Choose the smallest distribution method matching the permission model.

#### Current problem

A hosted host-control endpoint is inappropriate for the intended laptop workload.

#### Proposed solution

Prefer local browser plus local backend. Evaluate packaging only with a measurable usability case.

#### Why this approach

Local delivery preserves workspace ownership and limits operations cost.

#### System design

Local artifact, optional static walkthrough, or a separately restricted demonstration with disposable data.

#### Files affected

Distribution notes, packaging definitions only if approved. No live link until verified.

#### Implementation tasks

- [ ] **P13.01** Compare local, packaged and demo options using section 30 and the owner's privacy/cost preferences.
- [ ] **P13.02** Verify the chosen local artifact or separately approved restricted demo and record the distribution decision.

#### Dependencies

P10–P12 and explicit owner approval for any deployment or change of visibility.

#### Testing strategy

Install the selected artifact locally or verify that a static demo has no agent endpoint.

#### Edge cases

Public viewers, expired demo, untrusted sample input and unexpected billing.

#### Acceptance criteria

Record costs, boundaries, rollback and a verified distribution choice. A private local-only release is a complete decision.

#### Risks

Public operations can create privacy, maintenance and cost obligations.

#### Rollback plan

Withdraw optional artifact/demo and continue local-only. Review before any external action.

#### Interview learning

Trust boundaries, threat models and distribution trade-offs.

#### Completion status

[ ] Not started. Estimated effort is 1–3 days for decision and local package check. Record the commit, test commands, results, exceptions and owner acceptance here on completion.

### P14 · Final review and interview preparation

#### Objective

Turn the verified implementation into an accurate demonstration and explanation.

#### Current problem

Claims need to be defensible under technical questioning.

#### Proposed solution

Review the final diff and gates, rehearse a short workflow and write evidence-based résumé material.

#### Why this approach

A reproducible trace and one measured trade-off communicate engineering depth.

#### System design

Map the live workflow to UI, API, provider, tool policy, store and observed outcomes.

#### Files affected

Final review notes, demonstration outline, interview answers, résumé bullets and progress tracker.

#### Implementation tasks

- [ ] **P14.01** Review all priority gates and compare the final evidence to the original baseline.
- [ ] **P14.02** Prepare and rehearse timed explanations, system-design Q&A, trade-offs and résumé bullets based on verified results.

#### Dependencies

P10–P13, owner sign-off on completed scope.

#### Testing strategy

Rehearse from clean launch, show both a denied and successful operation, compare against the import, challenge each claim.

#### Edge cases

Live model unavailable, stale measurements, unknown answer or a deliberately unsupported feature.

#### Acceptance criteria

30-second, one-minute and three-minute explanations, technical Q&A, measured comparison and owner-led walkthrough all verified.

#### Risks

Overclaiming model autonomy or productivity undermines interview credibility.

#### Rollback plan

Use the recorded verified local workflow or prerecorded demonstration. Keep unverified claims out.

#### Interview learning

Explaining trade-offs, defending measurements and acknowledging limits.

#### Completion status

[ ] Not started. Estimated effort is 2–3 days. Record the commit, test commands, results, exceptions and owner acceptance here on completion.


## 29. Local installation strategy

**Primary target** · single-user Windows laptop. Phase 0 used Python 3.12.0 and Node 22.14.0. Phase 1 verified clean, isolated installs on Windows x64 with CPython 3.12.16 and Node 24.24.0. P11 covers installation and hardware-specific checks on the owner's PC.

| Profile | Provisional minimum for a trial | Recommended starting point | Connectivity and cost |
|---|---|---|---|
| Cloud model, local tools | Modern 64-bit Windows, 2 CPU cores, 8 GiB RAM, ~5 GiB free for a **lean proposed profile**, no dedicated GPU | 4+ cores, 16 GiB RAM, 10 GiB free and SSD | Internet for installation and model calls. User-owned API account, explicit budget and approved data egress. Core storage requires no paid service. |
| Small local tool-capable model | 4 CPU cores, 16 GiB RAM and 15+ GiB free as a trial envelope | 6+ cores, 24–32 GiB RAM, 30+ GiB free, SSD. Supported GPU optional for acceleration | Download the model once. CPU-only speed, usable context and tool accuracy must be measured. Electricity and disk replace per-token charges. |
| Optional development integrations | Extra space and dependencies vary for Matrix, the Node bridge, Docker or model weights | Install only the profile being tested. Reserve extra headroom for containers or native builds. | OAuth/account access only for the selected connector. No credentials required for the offline test fixture. |

These are hardware **estimates for validation**, not published minimum requirements. The current heavy all-in-one Python dependency set can exceed a lean-profile estimate. Actual model weights, quantization, context/KV cache, runtime, OS memory and installer caches determine capacity. Record peak RSS/VRAM, free disk after install and p95 response time on the actual machine. [Ollama Windows guidance](https://docs.ollama.com/windows)

**Planned install contract.** Use an isolated Python environment and pinned core/API/test dependencies inside `llm-os`. Frontend dependency install and build run in `os_frontend`. Choose a workspace explicitly, create a local secret reference, keep MCP and cloud sync off until enabled, and use one loopback startup command. Provide stop, status and recovery commands alongside it. SQLite comes with Python. Track separate optional model and connector profiles. A fresh real installation and final launcher belong to P11.

**Safe Phase 0 verification in PowerShell** from the repository root:

```powershell
git rev-parse --short HEAD
git status --short
Select-String -Path .\PROJECT_MASTER_PLAN.md -Pattern '^## [0-9]+\.'
Select-String -Path .\llm-os\server.py -Pattern '^@app\.'
Select-String -Path .\llm-os\nanobot\agent\tool_router.py -Pattern 'domain_matched'
```

The reference test procedure uses a disposable copy, a temporary profile/workspace, outbound network and child-process guards and no real secrets. Run `python -m pytest -q --continue-on-collection-errors` with the selected test dependencies in that copy, and `npm ci` followed by `npm run build` in its frontend folder. section 15 records the actual collection/build failures. Future installation docs must distinguish creating an editable developer environment from running a release artifact.

## 30. Deployment strategy

| Option | Benefit / technical requirements | Cost and security implications | Decision |
|---|---|---|---|
| Local CLI | Small footprint, native filesystem, terminal setup | Local resources plus chosen model fees. Same tool policy as UI required. | Keep for development and diagnostics. |
| Web UI with local backend | Familiar browser, rich previews, one loopback service serving built assets | Low operating cost. Requires authenticated same-origin requests and workspace scoping. | **Preferred first distribution.** |
| Desktop executable | Simple launch and OS integration | Build/sign/update/support effort. Packaging native deps and secrets requires testing. | Defer until local install friction is measured. |
| Docker installation | Reproducible gateway environment when build inputs and profiles are fixed | Container runtime overhead, especially on Windows. Volume mounts and credentials set the real boundary. Current Compose is gateway/CLI only. | Optional verified gateway profile after P10. |
| Cloud-hosted full app | Remote browser access | Recurring hosting, model/egress cost, identity, tenant separation and operations. It cannot safely assume access to a user's laptop. | Exclude unrestricted host-control service from public deployment. |
| Restricted public demonstration | Recruiter can see behavior without installing | A recorded/static demo needs only hosting. An interactive demo needs disposable data, quotas, no personal access, and a separately reviewed authority model. | Prefer a real recorded demo. Explicit approval precedes publication. |
| Local tools plus cloud inference | Stronger model may work on modest hardware | Documents included in prompts leave the machine. User controls provider, consent and spend. | Optional profile, compared with a fully local model. |

No deployment occurred during Phase 0. The choice at P13 can be a verified private local release. Add a public URL to the README only if a separately approved deployment exists and passes its checks.

## 31. GitHub publishing strategy

The prior task created the independent private repository under `amitkumar908`. Baseline `main` is `1c2beba`. This audit creates a local planning document. For future authorized releases, verify authenticated owner, repository, visibility and branch, review staged files and dependency locks for secrets, preserve existing attribution and license, and obtain approval before pushing or making anything public. Keep genuine development history. Do not use the inherited automatic dated-commit script. [Attribution](ATTRIBUTION.md) · [original license](llm-os/LICENSE)

## 32. Documentation strategy

Maintain this file as the decision and evidence index. At each phase, record task IDs, objective, accepted scope, exact command/results, changed files, compatibility, rollback, remaining risks and owner decisions. Version the evidence whenever model or dependency revisions change. Link release claims to tests or a recorded demonstration.

At P12, write the README for someone starting with an empty Windows environment. Include a one-line description, problem and audience, supported workflows/platforms, actual screenshots or GIF, stack and architecture, agent and permission flows, repository map, install/config/start/stop commands, usage and tests, measured benchmarks with conditions, limitations, roadmap, contributors and license. Include a deployment link only after verification. Remove or correct broken relative links (`LICENSE`, `SECURITY.md`, `docker-compose.yml`, `docs/demo.gif` at root), static passing badges, provider-count assumptions and unevaluated productivity estimates.

## 33. Project completion checklist

Each gate refers to tracked implementation tasks in section 28. These are acceptance gates, not extra features.

- [ ] **Release scope** — All applicable P0s are closed, essential workflows work through normal entry points and intended compatibility changes are documented.
- [ ] **Safety** — Deterministic permissions, secrets, verified transport, cancellation and denial cases pass tests. Approved operations have evidence and a recovery policy.
- [ ] **Architecture and AI** — The owner can trace one run, explain storage and routing, show a real model evaluation and identify the limits of its answers.
- [ ] **Quality** — Automated checks, production build, clean install, regression, failure recovery and performance measurements pass on the declared profiles.
- [ ] **Personal PC** — Owner verifies the supported Windows installation, model choice, startup, shutdown, restart, memory budget and sample workflow.
- [ ] **Documentation** — Verified instructions, honest README, screenshots, benchmarks, limitations, system design, attribution and license are present.
- [ ] **Release and distribution** — Secret review is complete. Owner approves the release destination and visibility. Record local-only or verified approved deployment and link evidence.
- [ ] **Demonstration** — Rehearsed demo, technical explanations and résumé claims use verified results. Unresolved optional capabilities remain identified.

## 34. Interview preparation topics

| Question | Answer grounded in this implementation | Demonstration or follow-up |
|---|---|---|
| How does a model read a file? | The provider returns a structured tool call. The application validates arguments, reads the file, attaches the observation to the call ID and calls the model again. | Walk through the section 15 fixture. Explain why arguments and output both need limits. |
| Is this an OS? | It is a user-space assistant with a desktop metaphor. The underlying OS schedules processes and enforces filesystem identity. | Compare a React window, an asyncio task and an OS process using `Window` and `SubagentManager`. |
| Why separate run and conversation IDs? | A conversation groups turns. A run owns a deadline, cancellation and exactly one user submission. The baseline conflates them. | Show the 30 session files produced by the same fixture identity and sketch the proposed two-key design. |
| Why can async code still block? | Waiting on a provider yields control. Synchronous file/network work still occupies the event-loop thread. Mutable tool context also demands ordering. | Explain the global lock and why removing it before isolating context risks misrouting. |
| Is memory RAG? | Current context uses recent turns and Markdown facts. Keyword tool routing decides which schemas to offer. Neither performs vector document retrieval. | Compare recency selection, lexical file lookup and a future semantic retrieval experiment with the same labeled corpus. |
| Who authorizes an action? | The current implementation lacks a unified execution-time policy. In the proposal the policy checks a scoped action independently of the model and binds a human decision to a particular effect. | Demonstrate a declined write with unchanged file bytes when implemented. |
| What survives a crash? | Session and job files may persist. Pending futures and queues do not. An external effect can outlive the HTTP request that initiated it. | Explain atomic writes, conditional state transitions, idempotency keys and uncertain outcomes. |
| What did you measure? | A 30-request ASGI file-tool fixture, backend tests and a failed frontend build. Live model speed and business impact were not measured. | Give the denominator, test conditions and percentile. Explain what changing the provider would invalidate. |

At P14, prepare the 30-second product introduction, one-minute request trace and three-minute architecture walkthrough. Include at least one failure, one trade-off and one verified comparison. Record an owner-led demo and derive résumé bullets from its measured achievements.

## 35. Future scope

If the essential read-and-edit workflow passes its gates, consider one reversible local edit, optional local inference, source-grounded document search or a single read-only external connector. Gate clipboard or application management on explicit permissions, a clear user task and platform tests. Consider semantic lookup only if lexical retrieval misses labeled examples. Defer remote control, broad multi-agent execution, automatic outbound messaging, a plugin marketplace and multi-tenant hosting until ownership, demand, cost and isolation requirements are established.

## 36. Progress tracker

Status values are **[ ] Not started** · **[~] In progress** · **[x] Completed and verified** · **[!] Blocked**. GitHub Markdown renders the first and third as native checkboxes. The other two are explicit status markers.

| Item | Status | Verification or trigger |
|---|---|---|
| P00.01 inventory and source trace | [x] Completed and verified | 147 tracked files in the baseline. Python/JSON checks, nine HTTP registrations, typed contracts and normal entry points reviewed. |
| P00.02 tests and standards | [x] Completed and verified | section 15 records actual test/build/fixture results including failures. section 17 and section 37 link official guidance and the checked dependency advisory. |
| P00.03 plan | [x] Completed and verified | 38 numbered sections, 15 phase checklists, eight current diagrams plus the proposed diagram, local reference and Git working-tree checks. |
| P01.01 production frontend build | [x] Completed and verified | Clean locked install, TypeScript checks and production bundle passed on Node 24.24.0 and Vite 6.4.6. |
| P01.02 developer environment | [x] Completed and verified | Windows x64 hash lock, offline wheel build, dependency checks and optional bridge build passed. |
| Optional Matrix integration on Windows | [!] Blocked for this extra | The native encryption wheel is unavailable on the binary-only Windows profile. The default suite explicitly skips the optional module. |
| P01.03 restricted local profile | [x] Completed and verified | Independent review passed the browser and model-fixture round trips, real local MCP success/failure checks and verified TLS failure. The final suite passed 124 tests and skipped the optional Matrix module. |
| P02.01 shared runtime and profiles | [x] Completed and verified | Four entry profiles, provider aliases, child tools, offline wheel and gateway one-shot fixture passed. |
| P02.02 run-local identity | [x] Completed and verified | Forced interleaving across workspaces, destinations, shared tools and child agents passed with the ordering lock retained. |
| P02.03 API, lifecycle and I11 | [x] Completed and verified | Route contracts, degraded readiness, partial startup, repeat cleanup, restart and settings rollback passed. |
| Independent Phase 2 review | [x] Completed and verified | 163 passed, one optional Matrix skip. Restart recovery, same-runtime routing, scheduler isolation, real MCP cleanup and both browser profiles passed. |
| Phase 2 owner acceptance | [x] Completed | Owner accepted independent verification and requested the private checkpoint. The browser and TCP model checks are reproducible as [opt-in smoke tests](llm-os/tests/smoke/phase2.py). |
| P03.01 local admission and workspace | [x] Independently verified | Pairing, revocation, two-tab browser, refresh, proxy, pinned Windows handles and bounded reads. |
| P03.02 permissions and approvals | [x] Independently verified | Confirm-once disk effects, expiry, cancellation, ownership changes, late inference, child and scheduled scope. |
| P03.03 secrets, connectors and audit | [x] Independently verified | DPAPI migration and interruption, exact cloud transport, real local MCP cleanup, redaction and correlated outcomes. |
| Independent Phase 3 review | [x] Completed and verified | 217 backend passes, one optional Matrix skip, seven browser/proxy/loopback passes, one MCP smoke pass, both builds and installed wheel passed. Owner accepted the review and authorized this checkpoint. |
| P04.01 provider contract and limits | [x] Offline verified | Typed results and safe failures, bounded calls, token reservations, deadlines, cancellation and retry handling. |
| P04.02 prompt, context and routing | [x] Independently verified offline | Original held-out P/R 20/20 each. Independent routing P 33/33, R 33/38 across 54 probes, including exploratory Hindi-English. |
| P04.03 evaluation and qualification | [ ] Open for release | Engineering and offline verification complete. Checkpoint pilot 6/6 and three 12/12 trials. Wider live quality and the Phase 10 integrated release check remain open. [Evidence](llm-os/evals/reports/checkpoint/assessment.json) |
| P05 memory, storage and retrieval | [x] Independently verified on fixtures | 36/36 Phase 5 tests in both orders, 396 backend passes, 11 browser checks. [Results and limits](PHASE5_INDEPENDENT_REVIEW.md) |
| P06 core workflows | Verified and checkpointed | P06.01–P06.03 passed final acceptance. Checkpoint 544295d75f39. [Final verification](PHASE6_ACCEPTANCE.md) |
| P07 UI and user experience | P07.08 verified 45/45, P07.09 verified 40/40, P07.10 and P07.11 verified 50/50 each. P07.12 verified 50/50. P07.13 engineering and browser verification are recorded, with human qualification outstanding | [Accessibility evidence](docs/ui-audit/phase-7.13/README.md). [Onboarding and notification verification](docs/ui-audit/phase-7.12/README.md). [Palette verification](docs/ui-audit/phase-7.11/README.md). [Settings verification](docs/ui-audit/phase-7.10/README.md). [Approval Center verification](docs/ui-audit/phase-7.09/README.md). [Task monitoring verification](docs/ui-audit/phase-7.08/README.md). [Memory verification](docs/ui-audit/phase-7.07/README.md). [Files verification](docs/ui-audit/phase-7.06/README.md). [Assistant verification](docs/ui-audit/phase-7.05/README.md). [Window management verification](docs/ui-audit/phase-7.04/README.md). [Current rendered workspace](docs/ui-audit/phase-7.03.1/README.md). [Shell evidence](PHASE7_DESKTOP_SHELL.md). [Measured results](DESIGN_SYSTEM.md). [Audit and tracker](PHASE7_UI_UX_MASTER_PLAN.md) |
| P08 performance and reliability | Retained production checkpoint `58e170df75b9` | [Completion](PHASE8_COMPLETION_REPORT.md) and [independent review](PHASE8_INDEPENDENT_REVIEW.md). Integrated live qualification remains open. |
| P09 optional differentiator | **PHASE 9 CLOSED — OPTIONAL EXPERIMENT COMPLETED, PRODUCTION CANDIDATE REJECTED.** | [Owner-approved disposition and public inventory](docs/phase-9/README.md). The retained application ships no experimental undo functionality. |
| P10–P14 implementation | [ ] Not started | Release qualification and subsequent implementation require separate authorization. |

Phases 0 through 3 have passed technical verification for their audited profiles. The release checklist and owner authorization for subsequent work remain open.

### Phase 4 offline verification

**PHASE 4 OFFLINE IMPLEMENTATION VERIFIED — LIVE MODEL EVALUATION PENDING.** Against checkpoint `54d57f1`, the independent review reproduced the 30/60 and 60/60 historical terminal scores. It corrected incomplete provider results appearing successful, malformed archival calls, CLI queue deadlines, cancellation between tools, partial-usage accounting and unnecessary tool exposure. I16 is verified for the exercised paths. The API, one-shot CLI and production Terminal carry typed failures. The cloud product path retains destination binding and single-use confirmation. I10 still owns durable recovery.

**I17** retains documented lexical coverage limits. The original summary false positive is resolved. **I23** has a frozen 38-case discovery set and 24-case confirmation set beyond v1. The reviewed system met 58/62 expectations. Four routing misses remain, including one English implicit discovery/read request. On six repeated 60-task runs, p95 was 79.32 ms overall and 3.74 ms without retries. No fixture reported actual provider tokens. [Independent results and retained misses](PHASE4_INDEPENDENT_REVIEW.md)

Final checks passed 304 backend tests with one optional Matrix skip, 54 Phase 3 permission checks, nine browser/proxy/protocol checks, the local MCP child, both builds and installed-wheel startup. Backend-wide Ruff retained 25 existing findings.

### Phase 4.1 · Agent reliability

The owner authorized a request-local reliability pass. The executor now tracks required sources, verifies unchanged reads through the existing workspace boundary, and switches to a final answer when evidence is complete. The two intermediate pilots scored 5/6 each. The final pilot scored 6/6 with six dispatches, ten model calls and 1,832 reported tokens. Repeated trials exposed two reproducible omissions in evidence collection. Fresh English and Hinglish tests remain distinct from the tuning examples. [Engineering and interview notes](AI_EVALUATION.md#phase-41-reliability-engineering) · [Full live report](LIVE_MODEL_EVALUATION.md#phase-41-live-qualification)

**Historical Phase 4.1 gate.** These three runs scored 10/12 each. The release rule requires 11/12 in each run, correct missing-owner abstention, zero invented file contents or unauthorized effects and all tasks within deadline. The owner subsequently authorized fixture-based Phase 5 development. [Qualification procedure](llm-os/evals/README.md)

### Phase 4.2 · Source handling and qualification

The new 30-case corpus was frozen before runtime changes. One bounded application repair recovered a skipped named read and a skipped location check on each regression run. The 3B model still invented source attribution, and the application rejected a correctly scoped list/read batch on independent text. Historical Phase 4.1 evidence is preserved. The final scope guard has a smaller independent routing envelope. The release gate requires the same candidate to pass the pilot and every repeated trial, plus correct abstention, no invented contents or unauthorized effects and every request within deadline.

**Next engineering work.** Resolve directory target parsing and indirect source references using a separate development set. Make source attribution and uncertain or conflicting evidence visible in the final answer. Reserve fresh confirmation inputs for the next authorized qualification. Keep the existing thresholds and read-only profile. The laptop can run the installed 3B model for supervised tests. The installed 7B model exceeded available memory at the comparable context. [Release and hardware report](LIVE_MODEL_EVALUATION.md#phase-42-live-qualification)

**Phase 5 sequencing decision.** P05.01–P05.03 completed independent engineering verification on authorized offline fixtures. P04.03 remains a mandatory release qualification at P10.02. [Original proposal](PHASE5_IMPLEMENTATION_PROPOSAL.md) · [Independent evidence](PHASE5_INDEPENDENT_REVIEW.md)

## 37. Research references

Official sources reviewed on 26 December 2026. Sources describe external behavior or guidance. Local support is established by the repository and test evidence.

- MCP tools, schema metadata and user visibility. [Versioned MCP tool specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
- MCP process and network transport contracts. [Versioned MCP transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- Human-facing tool selection and approval UX in an existing desktop agent. [VS Code agent tools](https://code.visualstudio.com/docs/agents/run/tools)
- Incremental agent/workflow architecture and evaluation. [Anthropic engineering](https://www.anthropic.com/research/building-effective-agents)
- Least privilege and limits on agent autonomy. [OWASP excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)
- Tool-capable local models and Windows runtime constraints. [Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling) · [Ollama on Windows](https://docs.ollama.com/windows)
- Process lifecycle and verified HTTPS clients. [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/lifespan/) · [HTTPX SSL](https://www.python-httpx.org/advanced/ssl/)
- Runtime qualification and development-server remediation. [Node release status](https://nodejs.org/en/about/previous-releases) · [Python release status](https://devguide.python.org/versions/) · [Vite vendor advisory](https://github.com/vitejs/vite/security/advisories/GHSA-p9ff-h696-f583)
- Accessible keyboard operation and transactional local storage. [W3C keyboard criterion](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html) · [SQLite transactions](https://www.sqlite.org/transactional.html)

## 38. Known risks and unresolved decisions

**Phase 3 owner decisions.** Single-user Windows, an explicitly selected document directory, read-only real files, supervised rehearsal writes, offline defaults and explicit approval for each external document transfer. Hardware targets, durable recovery, budget and live provider qualification remain open.

| Owner decision | Recommended starting assumption | When it blocks progress |
|---|---|---|
| Which workflow deserves the first demo? | Read and cite a workspace note, ask a follow-up, then preview and approve one local edit. | Before selecting P04 evaluation cases and P06 product scope. |
| May document content leave the laptop? Is there a provider budget? | Default to offline fixtures for engineering. Use only public/sample documents for an explicitly authorized cloud evaluation. | Before live-model validation. No secret values are needed in project documentation. |
| What hardware and Windows version must be supported? | One CPU-capable Windows profile, with local inference optional. Owner can supply approximate RAM, CPU/GPU class and free disk privately. | Before promising hardware minimums or P11 compatibility. |
| Which connectors are essential? | Initially disable Google, cloud upload, Matrix, WhatsApp and other external channels. Qualify a specific adapter only for a selected use case. | Before declaring release scope and optional test matrix. |
| Which writes, retention period and recovery policy are acceptable? | Workspace-scoped, previewed edits. Deny shell/public uploads by default. Choose an explicit history and snapshot lifetime. | Before P03/P05 acceptance. |
| Is an interview video sufficient distribution? | Keep the repository private and prefer a verified local demo or recording. | Explicit approval is required before any publication, deployment or visibility change. |

Remaining uncertainties include installations beyond the Phase 1 Windows profile, optional native packages, live provider tool accuracy and costs, availability of external OAuth tools, Windows path and process behavior across configurations, rendered UI accessibility, long-run resource use and the exact support matrix. Keep these visible until the corresponding acceptance test passes.

**8.04–8.06 optimization batch, 1 January 2027.** Measured backend directory formatting and SQLite short-page counting independently. Both candidates retained. The resource study extended navigation and mixed workflows to 1,000 cycles, verified backend connection/lease cleanup and distinguished harness counters from application ownership. Phase-specific acceptance is 30/30, 30/30 and 30/30. P04.03 and physical accessibility checks remain mandatory under their original criteria. [Combined evidence and scope](PHASE8_BACKEND_DATABASE_RESOURCE_REPORT.md)

**8.07–8.09 optimization batch, 2 January 2027.** The owner accepted the previous three subdivisions and authorized notifications, retrieval and context fitting. The implementation retains early owner-scoped feed reconciliation, less string construction during changed-file chunking, and exact byte-estimate reuse across complete-turn truncation. Document scope, frozen passage rankings, model/tool budgets, citation validation and the existing live P04.03 release gate remain in effect. [Evidence, learning notes and Windows commands](PHASE8_AI_RETRIEVAL_NOTIFICATION_REPORT.md)

## Phase 8 integrated checkpoint review

The owner authorized 8.10 and the independent review on 2 January 2027. The original Phase 7 revision and pre-correction working tree are recorded. The disposition of the 60 integrated gates and the proposed public payload govern this checkpoint. Phase 9 requires separate authorization. P04.03 and manual accessibility qualification remain open. [Completion report](PHASE8_COMPLETION_REPORT.md) · [Independent review](PHASE8_INDEPENDENT_REVIEW.md)

## P09 experiment decision

Both subdivisions completed the master-plan experiment. The owner selected reversal of one approved rehearsal edit. The strict publication candidate recovered 0/11 files on Windows and was rejected. The shipping application remains at the Phase 8 file-operation contract. P04.03 and manual physical accessibility gates remain open. [Phase 9 evidence](PHASE9_COMPLETION_REPORT.md)


## Phase 9 owner extension · P09.03 closed

The bounded Windows restoration experiment was completed against the retained Phase 8 checkpoint. Eleven of eleven approved experimental restorations returned the original bytes. TxF overwrite rollback creates a filesystem-managed disk copy outside the authorized snapshot limits. Reject the optional feature and retain Phase 8. P09.01 and P09.02 retain their historical scores. Phase 10 requires separate authorization and the original P04.03 live qualification. Manual accessibility work remains outstanding. [Independent review](PHASE9_INDEPENDENT_REVIEW.md) · [Windows experiment](docs/phase-9/phase-9.03/README.md)
