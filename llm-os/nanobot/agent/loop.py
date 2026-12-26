"""Agent loop: the core processing engine."""

from __future__ import annotations

import asyncio
import weakref
from contextvars import ContextVar
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Awaitable, Callable

from loguru import logger

from nanobot.agent.context import ContextBuilder
from nanobot.agent.inference import Usage, run_turn
from nanobot.agent.memory import MemoryStore
from nanobot.agent.run import RunContext, bind_run
from nanobot.agent.subagent import SubagentManager
from nanobot.agent.tools.cloud_sync import CloudSyncTool
from nanobot.agent.tools.cron import CronTool
from nanobot.agent.tools.message import MessageTool
from nanobot.agent.tools.spawn import SpawnTool
from nanobot.agent.tools.workspace import workspace_tools
from nanobot.bus.events import InboundMessage, OutboundMessage
from nanobot.bus.queue import MessageBus
from nanobot.config.schema import ExecutionLimits
from nanobot.permissions.policy import Audit
from nanobot.permissions.workspace import Workspace
from nanobot.providers.base import LLMProvider
from nanobot.providers.errors import Failure, InferenceError
from nanobot.session.manager import Session, SessionManager

if TYPE_CHECKING:
    from nanobot.config.schema import ChannelsConfig, ExecToolConfig
    from nanobot.cron.service import CronService


_usage = ContextVar("inference_usage", default=None)


class AgentLoop:
    """
    The agent loop is the core processing engine.

    It:
    1. Receives messages from the bus
    2. Builds context with history, memory, skills
    3. Calls the LLM
    4. Executes tool calls
    5. Sends responses back
    """

    _TOOL_RESULT_MAX_CHARS = 500

    def __init__(
        self,
        bus: MessageBus,
        provider: LLMProvider,
        workspace: Path,
        model: str | None = None,
        max_iterations: int = 40,
        temperature: float = 0.1,
        max_tokens: int = 4096,
        memory_window: int = 100,
        reasoning_effort: str | None = None,
        brave_api_key: str | None = None,
        web_proxy: str | None = None,
        exec_config: ExecToolConfig | None = None,
        cron_service: CronService | None = None,
        restrict_to_workspace: bool = False,
        session_manager: SessionManager | None = None,
        mcp_servers: dict | None = None,
        channels_config: ChannelsConfig | None = None,
        read_only_root: Path | None = None,
        boundary: Workspace | None = None,
        audit: Audit | None = None,
        limits: ExecutionLimits | None = None,
    ):
        from nanobot.config.schema import ExecToolConfig
        self.bus = bus
        self.channels_config = channels_config
        self.provider = provider
        self.document_root = read_only_root if read_only_root is not None else workspace
        self.boundary = boundary or Workspace(self.document_root)
        if read_only_root is None:
            self._scratch = TemporaryDirectory(prefix="llm-os-direct-")
            workspace = Path(self._scratch.name)
        self.workspace = workspace
        self.model = model or provider.get_default_model()
        self.limits = limits or ExecutionLimits()
        self.max_iterations = max_iterations
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.memory_window = memory_window
        self.reasoning_effort = reasoning_effort
        self.brave_api_key = brave_api_key
        self.web_proxy = web_proxy
        self.exec_config = exec_config or ExecToolConfig()
        self.cron_service = cron_service
        self.restrict_to_workspace = restrict_to_workspace

        self.context = ContextBuilder(workspace, read_only=True)
        self.sessions = session_manager or SessionManager(workspace, migrate_legacy=False)
        self.tools = workspace_tools(self.document_root, boundary=self.boundary, restricted=restrict_to_workspace,
                                     read_only=read_only_root is not None, execution=self.exec_config,
                                     search_key=brave_api_key, proxy=web_proxy)
        if audit is not None:
            self.tools.audit = audit
        self.subagents = SubagentManager(
            provider=provider,
            workspace=self.document_root, boundary=self.boundary, audit=self.tools.audit,
            bus=bus, limits=self.limits,
            model=self.model,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            reasoning_effort=reasoning_effort,
            brave_api_key=brave_api_key,
            web_proxy=web_proxy,
            exec_config=self.exec_config,
            restrict_to_workspace=restrict_to_workspace,
        )

        self._running = False
        self._consolidating: set[str] = set()  # Session keys with consolidation in progress
        self._consolidation_tasks: set[asyncio.Task] = set()  # Strong refs to in-flight tasks
        self._consolidation_locks: weakref.WeakValueDictionary[str, asyncio.Lock] = weakref.WeakValueDictionary()
        self._active_tasks: dict[str, list[asyncio.Task]] = {}  # session_key -> tasks
        self._processing_lock = asyncio.Lock()
        if read_only_root is None:
            self._register_default_tools()

    def _register_default_tools(self) -> None:
        """Register the default set of tools."""
        allowed_dir = self.workspace if self.restrict_to_workspace else None
        self.tools.register(CloudSyncTool(workspace=self.workspace, allowed_dir=allowed_dir))
        self.tools.register(MessageTool(send_callback=self.bus.publish_outbound))
        self.tools.register(SpawnTool(manager=self.subagents))
        if self.cron_service:
            self.tools.register(CronTool(self.cron_service))

    async def _run_agent_loop(self, initial_messages, on_progress=None, *, allow_tools=True):
        return await run_turn(self.provider, self.tools, initial_messages, model=self.model,
                              max_tokens=self.max_tokens, temperature=self.temperature,
                              reasoning_effort=self.reasoning_effort, max_iterations=self.max_iterations,
                              limits=self.limits, usage=_usage.get() or Usage(), on_progress=on_progress,
                              allow_tools=allow_tools)

    async def run(self) -> None:
        """Run the agent loop, dispatching messages as tasks to stay responsive to /stop."""
        self._running = True
        logger.info("Agent loop started")

        while self._running:
            try:
                msg = await asyncio.wait_for(self.bus.consume_inbound(), timeout=1.0)
            except asyncio.TimeoutError:
                continue

            if msg.content.strip().lower() == "/stop":
                await self._handle_stop(msg)
            else:
                task = asyncio.create_task(self._dispatch(msg))
                self._active_tasks.setdefault(msg.session_key, []).append(task)
                task.add_done_callback(lambda t, k=msg.session_key: self._finish_dispatch(k, t))

    def _finish_dispatch(self, key: str, task: asyncio.Task) -> None:
        group = self._active_tasks.get(key)
        if group and task in group:
            group.remove(task)
            if not group:
                del self._active_tasks[key]

    async def _handle_stop(self, msg: InboundMessage) -> None:
        """Cancel all active tasks and subagents for the session."""
        tasks = self._active_tasks.pop(msg.session_key, [])
        cancelled = sum(1 for t in tasks if not t.done() and t.cancel())
        for t in tasks:
            try:
                await t
            except (asyncio.CancelledError, Exception):
                pass
        sub_cancelled = await self.subagents.cancel_by_session(msg.session_key)
        total = cancelled + sub_cancelled
        content = f"⏹ Stopped {total} task(s)." if total else "No active task to stop."
        await self.bus.publish_outbound(OutboundMessage(
            channel=msg.channel, chat_id=msg.chat_id, content=content, request_id=msg.request_id,
        ))

    async def _dispatch(self, msg: InboundMessage) -> None:
        """Process a message under the global lock."""
        try:
            async with asyncio.timeout(self.limits.task_seconds), self._processing_lock:
                response = await self._process_message(msg)
                if response is None:
                    if msg.channel != "cli":
                        return
                    response = OutboundMessage(channel=msg.channel, chat_id=msg.chat_id, content="")
        except TimeoutError:
            response = self._failure(msg, InferenceError(Failure.TIMEOUT))
        except asyncio.CancelledError:
            await self.bus.publish_outbound(self._failure(msg, InferenceError(Failure.CANCELLED)))
            raise
        except Exception:
            logger.warning("Agent turn failed")
            response = self._failure(msg, InferenceError(Failure.UNAVAILABLE))
        response.request_id = msg.request_id
        await self.bus.publish_outbound(response)

    @staticmethod
    def _failure(msg, exc):
        return OutboundMessage(channel=msg.channel, chat_id=msg.chat_id, content=str(exc),
                               request_id=msg.request_id, metadata={"_failed": True, "_status": exc.status,
                                                                   "_error": exc.code.value})

    async def cancel_pending(self) -> None:
        """Drain owned tasks before their provider and workspace are closed."""
        tasks = {task for group in self._active_tasks.values() for task in group}
        tasks.update(self._consolidation_tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        await self.subagents.cancel_all()

    @property
    def busy(self) -> bool:
        return (self._processing_lock.locked() or any(self._active_tasks.values())
                or bool(self._consolidation_tasks) or self.subagents.get_running_count() > 0)

    def stop(self) -> None:
        """Stop the agent loop."""
        self._running = False
        logger.info("Agent loop stopping")

    async def _process_message(
        self,
        msg: InboundMessage,
        session_key: str | None = None,
        on_progress: Callable[[str], Awaitable[None]] | None = None,
    ) -> OutboundMessage | None:
        run = RunContext.from_message(msg, self.document_root, session_key)
        usage = Usage()
        token = _usage.set(usage)
        try:
            async with asyncio.timeout(self.limits.task_seconds):
                with bind_run(run):
                    if isinstance(tool := self.tools.get("message"), MessageTool):
                        with tool.turn():
                            response = await self._process_turn(msg, run, on_progress)
                    else:
                        response = await self._process_turn(msg, run, on_progress)
        except InferenceError as exc:
            response = self._failure(msg, exc)
        except TimeoutError:
            response = self._failure(msg, InferenceError(Failure.TIMEOUT))
        finally:
            _usage.reset(token)
        if response is not None:
            response.metadata["_usage"] = asdict(usage)
        return response

    async def _process_turn(self, msg: InboundMessage, run: RunContext, on_progress) -> OutboundMessage | None:
        # System messages: parse origin from chat_id ("channel:chat_id")
        if msg.channel == "system":
            if msg.sender_id == "subagent" and msg.metadata.get("_child_failure"):
                error = InferenceError(Failure(msg.metadata["_child_failure"]))
                failed = self._failure(msg, error)
                failed.channel, failed.chat_id = run.channel, run.chat_id
                return failed
            channel, chat_id = run.channel, run.chat_id
            logger.debug("Processing local system message")
            key = run.session_key
            session = self.sessions.get_or_create(key)
            history = session.get_history(max_messages=self.memory_window)
            messages = self.context.build_messages(
                history=history,
                current_message=msg.content, channel=channel, chat_id=chat_id,
            )
            final_content, _, all_msgs = await self._run_agent_loop(messages, allow_tools=msg.sender_id != "subagent")
            self._save_turn(session, all_msgs, 1 + len(history), runtime_prefix=not self.context.read_only)
            self.sessions.save(session)
            return OutboundMessage(channel=channel, chat_id=chat_id,
                                  content=final_content or "Background task completed.", metadata=run.reply_metadata())

        logger.debug("Local turn")

        key = run.session_key
        session = self.sessions.get_or_create(key)

        # Slash commands
        cmd = msg.content.strip().lower()
        if cmd == "/new":
            lock = self._consolidation_locks.setdefault(session.key, asyncio.Lock())
            self._consolidating.add(session.key)
            try:
                async with lock:
                    snapshot = session.messages[session.last_consolidated:]
                    if snapshot:
                        temp = Session(key=session.key)
                        temp.messages = list(snapshot)
                        if not await self._consolidate_memory(temp, archive_all=True):
                            return OutboundMessage(
                                channel=msg.channel, chat_id=msg.chat_id,
                                content="Memory archival failed, session not cleared. Please try again.",
                                metadata={"_failed": True, "_error": Failure.ARCHIVE.value},
                            )
            except Exception:
                logger.warning("Session archival failed")
                return OutboundMessage(
                    channel=msg.channel, chat_id=msg.chat_id,
                    content="Memory archival failed, session not cleared. Please try again.",
                    metadata={"_failed": True, "_error": Failure.ARCHIVE.value},
                )
            finally:
                self._consolidating.discard(session.key)

            session.clear()
            self.sessions.save(session)
            self.sessions.invalidate(session.key)
            return OutboundMessage(channel=msg.channel, chat_id=msg.chat_id,
                                  content="New session started.")
        if cmd == "/help":
            return OutboundMessage(channel=msg.channel, chat_id=msg.chat_id,
                                  content="🐈 nanobot commands:\n/new — Start a new conversation\n/stop — Stop the current task\n/help — Show available commands")

        unconsolidated = len(session.messages) - session.last_consolidated
        if (unconsolidated >= self.memory_window and session.key not in self._consolidating):
            self._consolidating.add(session.key)
            lock = self._consolidation_locks.setdefault(session.key, asyncio.Lock())

            async def _consolidate_and_unlock():
                try:
                    async with lock:
                        await self._consolidate_memory(session)
                finally:
                    self._consolidating.discard(session.key)
                    _task = asyncio.current_task()
                    if _task is not None:
                        self._consolidation_tasks.discard(_task)

            _task = asyncio.create_task(_consolidate_and_unlock())
            self._consolidation_tasks.add(_task)

        history = session.get_history(max_messages=self.memory_window)
        initial_messages = self.context.build_messages(
            history=history,
            current_message=msg.content,
            media=msg.media if msg.media else None,
            channel=msg.channel, chat_id=msg.chat_id,
        )

        async def _bus_progress(content: str, *, tool_hint: bool = False) -> None:
            meta = run.reply_metadata()
            meta["_progress"] = True
            meta["_tool_hint"] = tool_hint
            await self.bus.publish_outbound(OutboundMessage(
                channel=msg.channel, chat_id=msg.chat_id, content=content, metadata=meta,
            ))

        final_content, _, all_msgs = await self._run_agent_loop(
            initial_messages, on_progress=on_progress or _bus_progress,
        )

        if final_content is None:
            final_content = "I've completed processing but have no response to give."

        self._save_turn(session, all_msgs, 1 + len(history), runtime_prefix=not self.context.read_only)
        self.sessions.save(session)

        if (mt := self.tools.get("message")) and isinstance(mt, MessageTool) and mt._sent_in_turn:
            return None

        logger.debug("Local turn")
        return OutboundMessage(
            channel=msg.channel, chat_id=msg.chat_id, content=final_content,
            metadata=run.reply_metadata(),
        )

    def _save_turn(self, session: Session, messages: list[dict], skip: int, *, runtime_prefix=True) -> None:
        """Save new-turn messages into session, truncating large tool results."""
        from datetime import datetime
        for m in messages[skip:]:
            entry = dict(m)
            role, content = entry.get("role"), entry.get("content")
            if role == "assistant" and not content and not entry.get("tool_calls"):
                continue  # skip empty assistant messages — they poison session context
            if role == "tool" and isinstance(content, str) and len(content) > self._TOOL_RESULT_MAX_CHARS:
                entry["content"] = content[:self._TOOL_RESULT_MAX_CHARS] + "\n... (truncated)"
            elif role == "user" and runtime_prefix:
                if isinstance(content, str) and content.startswith(ContextBuilder._RUNTIME_CONTEXT_TAG):
                    # Strip the runtime-context prefix, keep only the user text.
                    parts = content.split("\n\n", 1)
                    if len(parts) > 1 and parts[1].strip():
                        entry["content"] = parts[1]
                    else:
                        continue
                if isinstance(content, list):
                    filtered = []
                    for c in content:
                        if c.get("type") == "text" and isinstance(c.get("text"), str) and c["text"].startswith(ContextBuilder._RUNTIME_CONTEXT_TAG):
                            continue  # Strip runtime context from multimodal messages
                        if (c.get("type") == "image_url"
                                and c.get("image_url", {}).get("url", "").startswith("data:image/")):
                            filtered.append({"type": "text", "text": "[image]"})
                        else:
                            filtered.append(c)
                    if not filtered:
                        continue
                    entry["content"] = filtered
            entry.setdefault("timestamp", datetime.now().isoformat())
            session.messages.append(entry)
        session.updated_at = datetime.now()

    async def _consolidate_memory(self, session, archive_all: bool = False) -> bool:
        """Delegate to MemoryStore.consolidate(). Returns True on success."""
        return await MemoryStore(self.workspace).consolidate(
            session, self.provider, self.model,
            archive_all=archive_all, memory_window=self.memory_window, limits=self.limits, audit=self.tools.audit,
            usage=_usage.get() if archive_all else None,
        )

    async def process_direct(
        self,
        content: str,
        session_key: str = "cli:direct",
        channel: str = "cli",
        chat_id: str = "direct",
        on_progress: Callable[[str], Awaitable[None]] | None = None,
    ) -> str:
        """Process a message directly (for CLI or cron usage)."""
        msg = InboundMessage(channel=channel, sender_id="user", chat_id=chat_id, content=content)
        try:
            async with asyncio.timeout(self.limits.task_seconds), self._processing_lock:
                response = await self._process_message(msg, session_key=session_key, on_progress=on_progress)
        except TimeoutError:
            raise InferenceError(Failure.TIMEOUT) from None
        if response and response.metadata.get("_failed"):
            raise InferenceError(Failure(response.metadata["_error"]))
        return response.content if response else ""
