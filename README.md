<div align="center">

# 🧠 LLM OS

### *The Operating System Where Language Is the Interface.*

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=white)](https://react.dev)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](llm-os/LICENSE)
[![Dockerfile](https://img.shields.io/badge/Dockerfile-2496ED?style=for-the-badge&logo=docker&logoColor=white)](llm-os/Dockerfile)
[![Build Status](https://img.shields.io/badge/Build-Passing-brightgreen?style=for-the-badge)]()

**One prompt. Every tool. No context switching.**

[Windows setup](#windows-development-setup) · [Architecture](#-high-level-architecture) · [Features](#-key-features) · [Tech Stack](#-tech-stack) · [Use Cases](#-workflows--use-cases)

![LLM OS Demo](./docs/demo.gif)

---

</div>

![LLM OS Architecture](./architecture.jpeg)

## 🔮 The Paradigm Shift

Traditional operating systems force *you* to learn each application's interface, manually drag data between tools, and burn cognitive energy on constant context switching. **LLM OS inverts this model entirely.**

A single natural-language prompt can read your Gmail, draft a reply, create a Google Calendar event, write a Python script, execute it, upload the output to the cloud, and message you the result on Telegram — all without you touching a single button between start and finish. **The LLM is the kernel. Language is the system call.**

This is not a chatbot wrapped in a desktop skin. It's a **complete operating-system architecture** — with a process scheduler (ReAct engine), hierarchical memory (RAM + Disk with automatic garbage collection), a peripheral bus (MCP + native tools), a window manager (Zustand), subagent multiprocessing, and a 10-channel I/O layer — built from the ground up around an LLM core. **Zero LangChain. Zero LangGraph. Pure control.**

---

## ✨ Key Features

The default API supports local workspace browsing and a read-only chat profile. The broader tools and integration examples below describe the configured runtime. Each external integration needs its own setup and live verification.

| Feature | Description |
|:--------|:------------|
| **🧠 ReAct Reasoning Engine** | Custom multi-step tool-calling loop with up to **40 autonomous iterations** per request. The LLM reasons → acts → observes → adapts — until the task is done. No human in the loop. |
| **🗄️ 2-Tier Memory (RAM + Disk)** | **Session (RAM):** In-memory JSONL conversation history with a 100-message sliding window. **Disk:** LLM-consolidated long-term memory (`MEMORY.md`) + grep-searchable event log (`HISTORY.md`). **Automatic GC** compresses old messages when the window overflows. |
| **🔧 12+ Native Tools** | Filesystem R/W/Edit, shell execution (60s timeout + dangerous command blocking), web search (Brave API), web fetch (readability extraction), cloud sync (Supabase), cron scheduling, cross-channel messaging, and subagent spawning. |
| **🔌 MCP Peripheral Bus** | Configured mode can connect explicitly listed tool servers over stdio, SSE or streamable HTTP. Google Workspace requires an installed server and OAuth consent. |
| **🧭 ToolRouter (MMU)** | Domain-based context optimizer. Classifies each query → loads only relevant tools → keeps the context window lean. Critical for smaller, faster models. |
| **👥 Subagent Multiprocessing** | Spawn background agents for parallel task execution. Each subagent has its own tool registry and a 15-iteration budget. Results route back via the MessageBus. `/stop` cancels all active subagents. |
| **📡 10-Channel I/O** | Telegram, Discord, Slack, WhatsApp, Email (IMAP/SMTP), Feishu, DingTalk, Matrix, QQ, and the native REST API — all unified through a single async MessageBus. |
| **🖥️ Desktop Shell UI** | Full OS-like desktop environment: window manager, taskbar, file browser, embedded terminal, settings panel, and an AI chat bar — built in React 19 + TypeScript + Zustand 5. |
| **⏰ Cron Scheduler** | Schedule recurring tasks via natural language. The agent manages `jobs.json` and executes on schedule autonomously. |
| **☁️ Cloud Sync** | Upload workspace files to Supabase Storage with a single tool call. Returns a public URL instantly. |
| **🔄 Hot-Reload Config** | Change the LLM model, temperature, max tokens, or provider credentials at runtime via `POST /config/reload` — **zero restart required**. |
| **🧩 Skills System** | Extensible markdown-based skills with YAML frontmatter. Ships with GitHub, weather, summarizer, tmux, ClawHub, and skill-creator. Add your own or install from the registry. |
| **🔐 Security Hardened** | Path traversal protection, dangerous command pattern blocking (`rm -rf /`, fork bombs, `mkfs`), per-channel allow-lists, workspace sandboxing, API key masking, and localhost-only bridge binding. |
| **🛡️ Self-Correcting Execution** | Tool errors are caught, formatted with recovery hints, and re-injected into the reasoning loop. The LLM self-corrects on the next iteration — no human babysitting required. |

---

## 🎯 Workflows & Use Cases

### 1. 📧 The Meeting Follow-Up

**Single prompt:**
```
"Check my latest emails, summarize the top 3, draft a reply to the most
 urgent one, and create a follow-up task on my Google Tasks."
```

**What happens (zero intervention):**
1. Authenticates with Google via OAuth (MCP)
2. Searches Gmail → reads top messages → reasons about urgency
3. Drafts a contextual reply via Gmail compose
4. Creates a task on Google Tasks with a due date
5. Returns a formatted summary to you

> ⏱️ **Traditional workflow:** 4 apps, 12+ clicks, ~8 minutes.
> ⚡ **LLM OS:** 1 prompt, ~30 seconds.

---

### 2. 🔬 The Background Researcher

**Single prompt:**
```
"Spawn a subagent to research the top 5 competitors of Notion, write a
 comparison report as a markdown file, and upload it to the cloud."
```

**What happens:**
1. Main agent spawns a **background subagent** (independent ReAct loop, 15 iterations)
2. Subagent runs web searches → fetches pages → extracts data → writes `competitors.md`
3. Uploads the file to Supabase Storage → gets a public URL
4. Result is routed back to the main agent via the MessageBus
5. You get the summary + download link — while your main session stays free

---

### 3. ⏰ The Autonomous Scheduler

**Single prompt:**
```
"Every Monday at 9am, check my calendar for the week, summarize my
 meetings, and send me the digest on Telegram."
```

**What happens:**
1. Agent creates a cron job in `jobs.json`
2. Every Monday at 09:00, the cron service fires
3. Agent queries Google Calendar → builds a weekly digest
4. Sends the formatted summary to your Telegram via the MessageBus
5. Runs indefinitely — fully autonomous

---

## 🏗️ High-Level Architecture


```
┌──────────────────────────────────────────────────────────────────────┐
│                         LLM OS — User Space                         │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌─────────────────────┐  │
│  │ Desktop  │  │ Terminal │  │ Settings │  │   File Viewer       │  │
│  │   (UI)   │  │  (xterm) │  │  (GUI)   │  │   (workspace)       │  │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └─────────┬───────────┘  │
│       └──────────────┴─────────────┴──────────────────┘              │
│                        Window Manager (Zustand)                      │
│                          ↕ HTTP / REST API                           │
├──────────────────────────────────────────────────────────────────────┤
│                      LLM OS — Kernel Space                          │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐     │
│  │                    FastAPI Server Layer                      │     │
│  │      /execute  /health  /config  /workspace  /auth          │     │
│  └──────────────────────┬──────────────────────────────────────┘     │
│                         │                                            │
│  ┌──────────────────────▼──────────────────────────────────────┐     │
│  │                     MessageBus (IPC)                         │     │
│  │            Inbound Queue ←——→ Outbound Queue                 │     │
│  └──────────┬──────────────────────────────────┬───────────────┘     │
│             │                                  │                     │
│  ┌──────────▼──────────┐    ┌──────────────────▼──────────────┐     │
│  │    AgentLoop (CPU)  │    │     Outbound Dispatcher          │     │
│  │  ┌───────────────┐  │    │  Resolves per-request futures    │     │
│  │  │ ReAct Engine  │  │    │  Routes to: API / Telegram /     │     │
│  │  │ (40 iters max)│  │    │  Discord / Slack / Email / …     │     │
│  │  └───────┬───────┘  │    └──────────────────────────────────┘     │
│  │          │          │                                             │
│  │  ┌───────▼───────┐  │    ┌──────────────────────────────────┐    │
│  │  │  ToolRouter   │  │    │     Memory Architecture (MMU)     │    │
│  │  │  domain-based │  │    │  ┌─────────┐  ┌──────────────┐   │    │
│  │  │  filtering    │  │    │  │ Session  │  │ MemoryStore  │   │    │
│  │  └───────┬───────┘  │    │  │ (RAM)    │  │ (Disk)       │   │    │
│  │          │          │    │  │ JSONL    │  │ MEMORY.md    │   │    │
│  │  ┌───────▼───────┐  │    │  │ in-mem   │  │ HISTORY.md   │   │    │
│  │  │ Tool Registry │  │    │  └─────────┘  └──────────────┘   │    │
│  │  │ (Peripherals) │  │    └──────────────────────────────────┘    │
│  │  └───────────────┘  │                                            │
│  └─────────────────────┘    ┌──────────────────────────────────┐    │
│                             │   SubagentManager (Multicore)     │    │
│                             │   Background task execution       │    │
│  ┌──────────────────────────┴──────────────────────────────────┐    │
│  │                   Peripheral Bus (Tools)                      │    │
│  │  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌───────────┐ │    │
│  │  │ FS   │ │Shell │ │ Web  │ │Cloud │ │ Cron │ │ MCP (GWS) │ │    │
│  │  │R/W/E │ │ Exec │ │Search│ │ Sync │ │ Jobs │ │Gmail/Cal/ │ │    │
│  │  │ Dir  │ │      │ │Fetch │ │Supa  │ │      │ │Drive/Task │ │    │
│  │  └──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └───────────┘ │    │
│  └──────────────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────────────┘
```

**Data flow in one sentence:** User prompt → FastAPI → MessageBus inbound → AgentLoop builds context from memory + skills → ReAct loop calls tools via ToolRouter → final response → MessageBus outbound → resolved to the requesting channel.

---

## 🛠️ Tech Stack

| Layer | Technology |
|:------|:-----------|
| **LLM Runtime** | [LiteLLM](https://github.com/BerriAI/litellm) — multi-provider: Anthropic, OpenAI, Gemini, Groq, DeepSeek, Bedrock, 15+ providers |
| **Agent Core** | Custom ReAct loop (`nanobot v0.1.4`) — zero LangChain / LangGraph dependency |
| **API Server** | FastAPI + Uvicorn (async ASGI) |
| **Message Bus** | Custom async `MessageBus` built on `asyncio.Queue` |
| **Memory** | JSONL session history + Markdown long-term memory + LLM-driven consolidation |
| **Tool Protocol** | Model Context Protocol (MCP) — stdio / SSE / streamable HTTP |
| **Cloud Storage** | Supabase Storage (file sync + public URLs) |
| **Frontend** | React 19 + TypeScript + Vite 6 + Zustand 5 |
| **Containerization** | Optional Linux gateway Dockerfile with Python 3.12 and Node.js 24 |
| **Google Workspace** | `workspace-mcp` — OAuth 2.0 for Gmail, Calendar, Drive, Tasks |
| **Search** | Brave Search API |
| **Tool routing** | Keyword-based domain selection in the configured runtime |

---

## Windows development setup

The Phase 1 profile runs a local, read-only workspace API. The verified toolchain is 64-bit Python 3.12.16, uv 0.13.13 and Node 24.24.0 LTS with npm. The core build and tests use a Windows x64 hash lock. [uv installation](https://docs.astral.sh/uv/getting-started/installation/) · [Node LTS releases](https://nodejs.org/en/about/previous-releases)

### Install and verify the backend

From the repository root in PowerShell:

```powershell
Set-Location .\llm-os
uv venv --python 3.12.16 .venv
uv pip sync --python .\.venv\Scripts\python.exe --require-hashes --only-binary :all: requirements-windows-py312.lock
uv pip install --python .\.venv\Scripts\python.exe --offline --no-build-isolation --no-deps .
$env:LITELLM_LOCAL_MODEL_COST_MAP = 'True'
.\.venv\Scripts\python.exe -m pytest -q -rs
```

The sync command targets the new project environment. The lock contains the core, API, build and test dependencies. The project wheel builds offline from those installed tools. The Matrix module is an optional skip on the qualified Windows profile because its encryption dependency lacks a compatible binary wheel.

### Run locally

```powershell
# From llm-os, select a small folder to browse. Omit this line for an empty disposable workspace.
$env:LLM_OS_WORKSPACE = (Resolve-Path .\nanobot\templates).Path
.\.venv\Scripts\python.exe server.py
```

In another PowerShell window, check the service and read a file:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod 'http://127.0.0.1:8000/workspace/files/read?path=TOOLS.md'
```

With no model selected, health returns `status=ok` and `agent_ready=false`. Browsing works and `POST /execute` returns HTTP 503. Agent readiness requires the runtime and both HTTP message-bus consumers to be active. A live inference request is a separate check. The model can see only the `read_file` and `list_dir` tool schemas in this profile. Session state goes into a disposable directory separate from the selected folder.

To use an already running, tool-capable OpenAI-compatible local model, set `LLM_OS_LOCAL_MODEL` to its installed model name before starting the server. The endpoint is fixed to `http://127.0.0.1:11434/v1`. Phases 1 and 2 exercised the tool-call protocol with a local fixture. Model quality and performance on the owner's PC remain open.

### Build and launch the frontend

From a second PowerShell window at the repository root:

```powershell
Set-Location .\os_frontend
npm.cmd ci --ignore-scripts
npm.cmd run build
npm.cmd run dev -- --host 127.0.0.1 --strictPort
```

Open [the local desktop](http://127.0.0.1:5173). Vite proxies API requests to `127.0.0.1:8000`. Stop each terminal with Ctrl+C. The production bundle is generated under `os_frontend/dist`.

To check the file browser, select a workspace with a nested folder and a text file. Open the file from **workspace**, then select its parent in the breadcrumb. Text previews read up to 1,048,576 characters. Downloads return the full file. The desktop uses locally available fonts.

### Repeat the Phase 2 integration smoke tests

Build the production frontend first. From `llm-os`, run the following with the documented Windows environment and Google Chrome installed. The opt-in tests use disposable settings, workspaces and browser profiles. The model fixture needs the application's fixed loopback port 11434 free.

```powershell
uv pip install --python .\.venv\Scripts\python.exe playwright==1.57.0
.\.venv\Scripts\python.exe -m pytest -q tests/smoke/phase2.py
```

The browser opens a nested note, navigates back and checks a configured Settings save and reload. A separate fixture serves an OpenAI-compatible response over TCP and checks the agent's file-tool observation.

### Configured mode and optional packages

`python server.py --configured` starts the existing trusted-operator API on loopback using the operator's nanobot configuration. This mode exposes administrative routes and broader tool privileges. Keep it private. The supported Phase 1 test and demonstration profile is the default read-only mode.

| Extra | Purpose and qualification |
|---|---|
| `api` / `dev` | HTTP server and development checks. Both are included in the verified Windows lock. |
| `mcp` | Install the client extra and explicitly list each server under `tools.mcpServers` in the private configuration. An empty mapping starts no connector. Configured-mode health reports the startup result by server name. |
| `channels` / `web` / `cloud` | Optional messaging adapters, web content extraction/proxy support and Supabase uploads for configured operation. Live services require their own acceptance tests. |
| `matrix` | Native encryption dependencies. Outside the qualified Windows binary-only profile. |
| Google Workspace | Explicitly install/select a trusted external MCP server and configure its consent and credentials locally. The authorization helper expects a server named `google_workspace_mcp`. |
| WhatsApp / Docker | The CLI builds the locked bridge on first use and caches each build under `~/.nanobot/bridge-builds` by its inputs. The Dockerfile targets the optional Linux gateway. Real message delivery and container startup remain unverified in this phase. |

The [master plan](PROJECT_MASTER_PLAN.md) records the acceptance results, limitations and phase boundaries.

---

## ⚙️ Configuration & Extensibility

### Hot-Reload the LLM Config

In configured mode, Settings saves only the fields you edit. When a patch changes the selected provider, Save constructs a validation instance before replacing the settings file. A rejected selection returns 422 and preserves the previous file. Hot Reload applies eligible changes together. If the provider has become unavailable, a failed reload leaves the running model in service. If the server next starts with a provider it cannot construct, health reports an error and Settings remains available. Correct the selection, save and reload to restore execution.

Reload returns 409 while a live turn is active. Changes to the workspace, tools, channels or gateway return `restart_required`. Restart the configured server to apply those changes. An execution timeout can leave the original turn running, so submitting it again can repeat actions. [Independent Phase 2 verification](PROJECT_MASTER_PLAN.md#independent-phase-2-review)

```bash
curl -X POST http://localhost:8000/config/reload
# Example after changing the model: {"status": "reloaded", "changes": ["model", "provider re-instantiated"]}
```

Or update via the API:

```bash
curl -X PUT http://localhost:8000/config \
  -H "Content-Type: application/json" \
  -d '{"patch": {"agents": {"defaults": {"model": "anthropic/claude-sonnet-4"}}}}'
```

### Add a New Native Tool

1. Create a new file in `nanobot/agent/tools/` (e.g., `my_tool.py`)
2. Subclass `Tool` from `base.py`
3. Implement `execute(**kwargs)` and `to_schema()` (OpenAI function-calling format)
4. Register it in the intended profile. Workspace tools are assembled in `nanobot/agent/tools/workspace.py`. Parent-only tools are added by `AgentLoop._register_default_tools`.
5. Update the capability test for that profile. The default local profile exposes only `read_file` and `list_dir`.

### Use the Skills System

Skills are markdown-based capability extensions with YAML frontmatter:

```
nanobot/skills/
├── github/       # Interact with GitHub via gh CLI
├── weather/      # Weather info via wttr.in + Open-Meteo
├── summarize/    # Summarize URLs, files, YouTube videos
├── tmux/         # Remote-control tmux sessions
├── clawhub/      # Search & install skills from the registry
└── skill-creator/  # Create new skills interactively
```

Skills can be **always-active** or **loaded on-demand**. Requirements are auto-checked at boot.

### Connect an MCP Tool Server

Add external tool servers in `~/.nanobot/config.json`:

```json
{
  "tools": {
    "mcpServers": {
      "my-server": {
        "command": "npx",
        "args": ["-y", "@my-org/my-mcp-server"],
        "transport": "stdio"
      }
    }
  }
}
```

Supports `stdio`, `sse`, and `streamableHttp` transports.

---

## 📡 Supported I/O Channels

| Channel | Transport | Config Key |
|:--------|:----------|:-----------|
| **REST API** | HTTP POST `/execute` | Built-in |
| **React Desktop** | HTTP (via API) | Built-in |
| **Telegram** | Bot API | `channels.telegram` |
| **Discord** | Bot Gateway | `channels.discord` |
| **Slack** | Slack SDK | `channels.slack` |
| **WhatsApp** | Node.js bridge (localhost) | `channels.whatsapp` |
| **Email** | IMAP/SMTP | `channels.email` |
| **Feishu (Lark)** | Lark SDK | `channels.feishu` |
| **DingTalk** | Stream SDK | `channels.dingtalk` |
| **Matrix** | Matrix NIO | `channels.matrix` |
| **QQ** | QQ Bot SDK | `channels.qq` |

All channels route through the same `MessageBus` — the agent doesn't know or care which channel you're on.

---

## 🔐 Security

LLM OS ships with defense-in-depth security controls:

- **🛡️ Path Traversal Protection** — All file operations are sandboxed to the workspace
- **🚫 Dangerous Command Blocking** — `rm -rf /`, fork bombs, `mkfs.*`, raw disk writes are blocked
- **🔑 Per-Channel Allow-Lists** — Restrict access by user ID per channel
- **🔒 API Key Masking** — Sensitive keys are masked in all API responses
- **🏠 Localhost Bridge Binding** — WhatsApp bridge binds to `127.0.0.1` only
- **⏱️ Execution Timeouts** — Shell commands (60s), HTTP requests (30s), full pipeline (15min)
- **📁 Workspace Sandboxing** — Optional `restrictToWorkspace: true` for strict isolation

See [SECURITY.md](SECURITY.md) for the full policy, production deployment checklist, and incident response playbook.

---

## 📄 License

[MIT](LICENSE) — see the LICENSE file for details.

---

<div align="center">

**LLM OS** — *Your computer, understood.*

[⬆ Back to Top](#-llm-os)

</div>
