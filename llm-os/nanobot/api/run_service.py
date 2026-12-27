"""Single local admission owner. SQLite is authoritative across process lifetimes."""

import asyncio
import json
import sqlite3
import time
from contextlib import suppress
from uuid import uuid4

from fastapi import HTTPException

from nanobot.agent.progress import observer
from nanobot.agent.run import RunContext, bind_run
from nanobot.api.security import require_owner
from nanobot.bus.events import InboundMessage
from nanobot.permissions.policy import audit_request
from nanobot.providers.errors import Failure, InferenceError
from nanobot.session import run_store as repo
from nanobot.session.continuity import saved_turn
from nanobot.session.storage import ConflictError


class RunService:
    def __init__(self, state):
        self.state = state
        self.jobs = {}

        self.stopping = False

    @property
    def store(self):
        return self.state.history

    def submit(self, request, cid, client, payload, *, temporary=False):
        from nanobot.api import execution

        require_owner(request)
        s = self.state
        if self.stopping:
            raise HTTPException(503, "Server stopping")
        ready = s.agent and s.runtime.routing_ready and (temporary or not s.configured)
        if not ready and self.store.lease and temporary == cid.startswith(repo.RESERVED):
            previous = repo.existing(self.store, cid, client, payload)
            if previous:
                return previous, False
        if not s.agent:
            raise HTTPException(
                503,
                "Configured provider could not initialize"
                if s.provider_failed
                else "No model configured for this profile",
                headers={"X-Agent-Error": "configuration"},
            )
        if not s.runtime.routing_ready or (s.configured and not temporary):
            raise HTTPException(503, "Local execution unavailable")
        agent = s.agent
        deadline = time.time() + agent.limits.task_seconds
        try:
            rid, fresh = repo.admit(
                self.store,
                cid,
                client,
                payload,
                execution.MAX_INFLIGHT,
                deadline,
                type(agent.provider).__name__,
                agent.model,
                internal=temporary,
                occupied=len(s.inflight),
            )
        except repo.BusyError:
            raise HTTPException(
                429, "Local runtime is busy", headers={"Retry-After": "1"}
            ) from None
        if fresh:
            owner = request.state.owner
            audit = audit_request.get() or uuid4().hex

            def authorized():
                return (
                    not self.stopping
                    and owner == s.sessions.owner
                    and time.monotonic() < s.sessions.until
                )

            s.inflight.add(rid)
            task = asyncio.create_task(
                self.work(rid, cid, payload, authorized, temporary, audit, deadline),
                name="desktop-run-" + rid,
            )
            self.jobs[rid] = task
            task.add_done_callback(lambda t: self.finished(rid, t))
        return rid, fresh

    def finished(self, rid, task):
        self.jobs.pop(rid, None)
        self.state.inflight.discard(rid)
        # Consume exceptions even when a caller disconnected.
        if not task.cancelled():
            task.exception()

    async def work(self, rid, cid, payload, authorized, temporary, audit, deadline):
        agent = self.state.agent
        msg = InboundMessage(
            "api",
            payload.get("user_id", "owner"),
            f"api:{payload.get('user_id', 'owner')}:{rid}",
            payload["prompt"],
            request_id=audit,
            conversation_id=cid.lstrip("@"),
            durable_id=rid,
        )
        msg.session_key_override = msg.chat_id

        def check():
            if not authorized():
                raise InferenceError(Failure.DENIED)
            if asyncio.current_task().cancelling():
                raise asyncio.CancelledError()
            if time.time() >= deadline:
                raise InferenceError(Failure.TIMEOUT)
            return True

        def observed(kind):
            check()
            repo.event(self.store, rid, kind)

        token = observer.set(observed)
        try:
            async with asyncio.timeout(max(0, deadline - time.time())), agent._processing_lock:
                check()
                if not repo.move(
                    self.store, rid, "running", prompt=None if temporary else msg.content
                ):
                    return
                with bind_run(RunContext.from_message(msg, agent.document_root, None)):
                    if temporary:
                        return await self.one_shot(agent, rid, msg, check)
                    return await saved_turn(
                        self.store,
                        agent,
                        cid,
                        msg.content,
                        check,
                        payload.get("search_query"),
                        payload.get("evidence_mode", "grounded")
                        if payload.get("search_query")
                        else "excerpts",
                        rid=rid,
                        document=payload.get("document"),
                        compare_with=payload.get("compare_with"),
                        document_action=payload.get("document_action"),
                    )
        except asyncio.CancelledError:
            self.terminate(rid, "cancelled", "cancelled")
            raise
        except HTTPException as exc:
            code = (exc.headers or {}).get("X-Agent-Error", "unavailable")
            self.terminate(rid, code if code in {"cancelled", "uncertain"} else "failed", code)
            raise
        except InferenceError as exc:
            code = exc.code.value
            self.terminate(rid, code if code in {"cancelled", "uncertain"} else "failed", code)
        except TimeoutError:
            self.terminate(rid, "failed", "timeout")
        except ConflictError:
            self.terminate(rid, "failed", "conflict")
        except Exception:
            self.terminate(rid, "failed", "unavailable")
        finally:
            observer.reset(token)

    async def one_shot(self, agent, rid, msg, check):
        from nanobot.api.execution import decode_reply

        task = asyncio.current_task()
        agent._active_tasks.setdefault(msg.session_key, []).append(task)
        try:
            if msg.content.strip().lower() == "/stop":
                text, headers = "No active task to stop.", {}
            else:
                result = await agent._process_message(msg)
                check()
                if result is None:
                    raise InferenceError(Failure.EMPTY)
                text, headers = decode_reply(result)

            if repo.move(
                self.store, rid, "completed", usage=json.loads(headers.get("X-Agent-Usage", "{}"))
            ):
                # One-shot transcripts are private to the waiting call. Only the receipt survives.
                return text, headers
        finally:
            agent._finish_dispatch(msg.session_key, task)
            await agent.subagents.cancel_by_session(msg.session_key)

    def terminate(self, rid, status, code):
        with suppress(KeyError):
            if not repo.move(self.store, rid, status, error=code) and status != "cancelled":
                repo.move(self.store, rid, "cancelled", error="cancelled")

    def cancel(self, rid):
        row = repo.view(self.store, rid)
        status = row["status"]
        if status == "running" and rid not in self.jobs and row["conversation"] == "@rehearsal":
            # An intent may have reached disk before its outcome could be saved.
            # Cancellation cannot reverse it. Reconcile the receipt without dispatch.
            with self.store.tx(True) as db:
                intent = db.execute("SELECT * FROM file_intent WHERE run=?", (rid,)).fetchone()
                if intent:
                    outcome = repo.reconcile(self.store.boundary, intent)
                    db.execute(
                        "UPDATE run SET status=?,error=? WHERE id=? AND status='running'",
                        (outcome, "review_required" if outcome == "uncertain" else None, rid),
                    )
            return repo.view(self.store, rid)
        if status in {"queued", "awaiting_approval", "running"}:
            if status == "awaiting_approval":
                self.state.approvals.pop(rid, None)
            repo.move(
                self.store,
                rid,
                "cancelling" if status == "running" else "cancelled",
                error="cancelled",
            )
            if task := self.jobs.get(rid):
                task.cancel()
        return repo.view(self.store, rid)

    async def shutdown(self):
        self.stopping = True
        tasks = tuple(self.jobs.values())
        for rid in tuple(self.jobs):
            with suppress(KeyError, sqlite3.Error, OSError, ConflictError):
                # A storage failure cannot prevent releasing the owned provider task.
                self.cancel(rid)
        for task in tasks:
            if not task.cancelling():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
