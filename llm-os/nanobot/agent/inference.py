"""Bounded execution shared by the primary agent and its read-only children."""

import asyncio
import json
import random
from dataclasses import dataclass
from time import monotonic

from nanobot.agent.evidence import TurnEvidence
from nanobot.agent.progress import report
from nanobot.agent.tool_router import ToolRouter
from nanobot.agent.tools.base import ToolDenied, ToolFailure
from nanobot.agent.tools.filesystem import ObservedReads, observed_reads
from nanobot.permissions.policy import TOOL_CAPABILITIES, Audit, C, Decision, decide
from nanobot.providers.base import (
    ModelCapabilities,
    ModelRequest,
    ToolCallRequest,
    complete,
    visible_content,
)
from nanobot.providers.errors import Failure, InferenceError


@dataclass
class Usage:
    calls: int = 0
    tools: int = 0
    completed_tools: int = 0
    retries: int = 0
    corrections: int = 0
    reused_reads: int = 0
    synthesis_repairs: int = 0
    scheduled_tools: int = 0
    failed_operation: str | None = None
    reserved_tokens: int = 0
    reported_calls: int = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    count_method: str = "utf8_byte_estimate"
    elapsed_ms: float = 0

    def record(self, usage, reserve):
        if usage:
            self.reported_calls += 1
        for key, field in (("prompt_tokens", "input_tokens"), ("completion_tokens", "output_tokens"),
                           ("total_tokens", "total_tokens")):
            if key in usage:
                setattr(self, field, (getattr(self, field) or 0) + usage[key])
        measured = max(usage.get("total_tokens", 0), usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0))
        self.reserved_tokens += max(0, measured - reserve)


def token_counter(provider):
    # Legacy duck-typed providers and mocks may omit the optional tokenizer hook.
    if hasattr(type(provider), "count_input_tokens") or "count_input_tokens" in getattr(provider, "__dict__", {}):
        return getattr(provider, "count_input_tokens", None)
    return None


def fit(messages, schemas, provider, model, capacity, usage):
    """Drop oldest complete user turns. Never slice a call away from its observation."""
    starts = [i for i, m in enumerate(messages) if m["role"] == "user"]
    if not starts:
        raise InferenceError(Failure.INVALID)
    counter = token_counter(provider)
    byte_start = None
    byte_estimate = 0
    for start in starts:
        window = [messages[0], *messages[start:]]
        tokens = counter(window, schemas, model) if callable(counter) else None
        if type(tokens) is int and tokens >= 0:
            usage.count_method = "model_tokenizer_estimate"
        else:
            if byte_start is None:
                wire = json.dumps([window, schemas], separators=(",", ":"), ensure_ascii=False)
                byte_estimate = len(wire.encode("utf8")) + 8 * len(window) + 16
            else:
                dropped = messages[byte_start:start]
                wire = json.dumps(dropped, separators=(",", ":"), ensure_ascii=False)
                # Replace the dropped array's two brackets with its one separating comma.
                byte_estimate -= len(wire.encode("utf8")) - 1 + 8 * len(dropped)
            byte_start = start
            tokens = byte_estimate
            usage.count_method = "utf8_byte_estimate"
        if tokens <= capacity:
            return window, tokens
    raise InferenceError(Failure.CONTEXT)


def preflight(calls, registry, offered, seen):
    batch = set()
    for call in calls:
        if not isinstance(call.name, str) or not isinstance(call.id, str) or not call.id.strip():
            raise InferenceError(Failure.MALFORMED)
        if call.id in batch or call.id in seen:
            raise InferenceError(Failure.MALFORMED)
        batch.add(call.id)
        tool = registry.get(call.name)
        capability = TOOL_CAPABILITIES.get(call.name, C.UNKNOWN)
        decision = decide(capability, connected=registry.connected and call.arguments == {})
        if tool is None or decision != Decision.ALLOW:
            registry.audit.record(capability, Decision.DENY, "tool", "denied")
            raise InferenceError(Failure.DENIED)
        if call.name not in offered:
            raise InferenceError(Failure.UNSUPPORTED)
        if (not isinstance(call.arguments, dict) or tool.validate_params(call.arguments)
                or call.arguments.keys() - tool.parameters.get("properties", {}).keys()):
            raise InferenceError(Failure.MALFORMED)
    seen.update(batch)


async def request_model(provider, request, audit, limits, usage, reserve, deadline, sleep):
    while True:
        if monotonic() >= deadline:
            raise InferenceError(Failure.TIMEOUT)
        if usage.calls >= limits.model_calls or usage.reserved_tokens + reserve > limits.task_tokens:
            raise InferenceError(Failure.BUDGET)
        report("generation_started")
        usage.calls += 1
        usage.reserved_tokens += reserve
        try:
            with audit.operation(C.LOCAL_MODEL, decide(C.LOCAL_MODEL), "model"):
                async with asyncio.timeout(min(limits.request_seconds, max(0, deadline - monotonic()))):
                    reply = await complete(provider, request, on_usage=lambda counts: usage.record(counts, reserve))
            report("generation_returned")
            if usage.reserved_tokens > limits.task_tokens:
                raise InferenceError(Failure.BUDGET)
            output_tokens = reply.usage.get("completion_tokens")
            if output_tokens is None:
                # No usage report: bound generated payloads with the same conservative byte estimate.
                generated = [reply.content or "", reply.reasoning_content or ""]
                if reply.thinking_blocks:
                    generated.append(json.dumps(reply.thinking_blocks, ensure_ascii=False))
                for call in reply.tool_calls:
                    generated.append(json.dumps([call.id, call.name, call.arguments], ensure_ascii=False))
                output_tokens = sum(len(part.encode("utf8")) for part in generated)
            if output_tokens > request.max_tokens:
                raise InferenceError(Failure.OUTPUT)
            return reply
        except (ValueError, TypeError, UnicodeError, RecursionError):
            raise InferenceError(Failure.INVALID_RESPONSE) from None
        except TimeoutError:
            failure = InferenceError(Failure.TIMEOUT, temporary=True)
        except InferenceError as exc:
            failure = exc
        delay = max(failure.retry_after or 0, random.uniform(.05, .1) * (2 ** usage.retries))
        if (not failure.retryable or usage.retries >= limits.retries or usage.calls >= limits.model_calls
                or usage.reserved_tokens + reserve > limits.task_tokens or monotonic() + delay >= deadline):
            raise failure
        usage.retries += 1
        report("retry_scheduled")
        await sleep(delay)


def capabilities_for(provider, model):
    if hasattr(type(provider), "capabilities") or "capabilities" in getattr(provider, "__dict__", {}):
        query = getattr(provider, "capabilities", None)
        if callable(query):
            result = query(model)
            if isinstance(result, ModelCapabilities):
                return result
    return ModelCapabilities()


async def virtual_decision(provider, *, messages, tools, model, limits, audit=None, usage=None):
    """One bounded model decision for the existing archival and heartbeat protocols."""
    usage = usage or Usage()
    output = min(4096, limits.output_tokens)
    caps = capabilities_for(provider, model)
    capacity = min(limits.context_tokens, caps.context_tokens or limits.context_tokens)
    if tools and caps.tool_calls is False:
        raise InferenceError(Failure.UNSUPPORTED)
    window, tokens = fit(messages, tools, provider, model, capacity - output, usage)
    request = ModelRequest(window, tools, model, output, 0, None)
    try:
        async with asyncio.timeout(limits.task_seconds):
            reply = await request_model(provider, request, audit or Audit(), limits, usage,
                                        tokens + output, monotonic() + limits.task_seconds, asyncio.sleep)
            if usage.tools + len(reply.tool_calls) > limits.tool_calls:
                raise InferenceError(Failure.BUDGET)
            usage.tools += len(reply.tool_calls)
            return reply
    except TimeoutError:
        raise InferenceError(Failure.TIMEOUT) from None


async def run_turn(provider, registry, messages, *, model, max_tokens, temperature, reasoning_effort,
                   max_iterations, limits, usage, on_progress=None, sleep=asyncio.sleep, allow_tools=True):
    start = monotonic()
    deadline = start + limits.task_seconds
    reads = ObservedReads(limits.observation_chars)
    receipt_token = observed_reads.set(reads)
    try:
        async with asyncio.timeout(limits.task_seconds):
            user = next(m for m in reversed(messages) if m["role"] == "user")
            current = user["content"] if isinstance(user["content"], str) else ""
            output = min(max_tokens, limits.output_tokens)
            capabilities = capabilities_for(provider, model)
            capacity = min(limits.context_tokens, capabilities.context_tokens or limits.context_tokens)
            if len(current) > capacity - output:
                # With byte budgeting, each character needs at least one byte. Check the
                # essential turn before the lexical scan, respecting any model tokenizer.
                fit([messages[0], user], [], provider, model, capacity - output, usage)
            route = ToolRouter(registry).query(current if allow_tools else "")
            if route.tool_names and capabilities.tool_calls is False:
                raise InferenceError(Failure.UNSUPPORTED)
            used = []
            seen = set()
            evidence = TurnEvidence(current, route.tool_names)
            for iteration in range(max_iterations):
                final_only = evidence.ready(reads.reused)
                schemas = [] if final_only else route.tool_definitions
                context = messages
                instruction = ""
                if final_only:
                    instruction = "The completed calls give the source paths. Answer every part directly from their results."
                    if evidence.repair:
                        instruction += " Identify the result from each requested source."
                elif used and not evidence.refresh:
                    missing_tools, missing_paths = evidence.missing()
                    pending = missing_tools | ({"read_file"} if missing_paths else set())
                    if pending:
                        schemas = [s for s in schemas if s["function"]["name"] in pending]
                        instruction = "Use the remaining tools to collect the outstanding evidence for the request."
                if evidence.repaired_operation:
                    instruction += " The missing requested observation was obtained by the application. Use its tool result."
                if final_only and evidence.role_question:
                    instruction += (" Distinguish the author from the task owner. If an owner is absent, say so plainly."
                                    " Attribute conflicting statements and do not infer a person from a missing field.")
                if instruction:
                    context = [{**messages[0], "content": messages[0]["content"] + "\n" + instruction}, *messages[1:]]
                if final_only:
                    context = evidence.with_sources(context, limits.observation_chars)
                window, tokens = fit(context, schemas, provider, model, capacity - output, usage)
                request = ModelRequest(window, schemas, model, output, temperature, reasoning_effort)
                reply = await request_model(provider, request, registry.audit, limits, usage,
                                            tokens + output, deadline, sleep)
                assistant = {"role": "assistant", "content": reply.content}
                if reply.reasoning_content:
                    assistant["reasoning_content"] = reply.reasoning_content
                if reply.thinking_blocks:
                    assistant["thinking_blocks"] = reply.thinking_blocks
                calls = reply.tool_calls
                if (not calls and not usage.corrections and not evidence.repair
                        and usage.calls < limits.model_calls and iteration + 1 < max_iterations):
                    skipped = evidence.skipped_operation()
                    if skipped:
                        name, path = skipped
                        evidence.repair = True
                        evidence.repaired_operation = name
                        usage.synthesis_repairs += 1
                        usage.scheduled_tools += 1
                        calls = [ToolCallRequest(f"app_evidence_{iteration}", name, {"path": path})]
                        assistant = {"role": "assistant", "content": None}
                if not calls:
                    if usage.corrections and not used:
                        raise InferenceError(Failure.MALFORMED)
                    assistant["content"] = visible_content(reply.content)
                    missing_tools, missing_paths = evidence.missing()
                    unattributed = evidence.unattributed(assistant["content"])
                    if (missing_tools or missing_paths or unattributed) and used:
                        if not evidence.repair and usage.calls < limits.model_calls and iteration + 1 < max_iterations:
                            evidence.repair = True
                            usage.synthesis_repairs += 1
                            continue
                        assistant["content"] = evidence.partial()
                        if unattributed:
                            assistant["content"] += " Unverified source coverage: " + ", ".join(unattributed) + "."
                    elif missing_tools or missing_paths:
                        assistant["content"] = ("I do not have the requested workspace evidence. "
                                                "Please identify the file, folder or status to check.")
                    assistant["content"] = evidence.render(assistant["content"], model_answer=not (
                        missing_tools or missing_paths or unattributed))
                    messages.append(assistant)
                    return assistant["content"], used, messages
                if usage.tools + len(calls) > limits.tool_calls:
                    raise InferenceError(Failure.BUDGET)
                if final_only:
                    # Validate unexpected proposals, but never dispatch from an answer-only round.
                    preflight(calls, registry, route.tool_names, seen)
                    partial = evidence.render(evidence.partial(), model_answer=False)
                    messages.append({"role": "assistant", "content": partial})
                    return partial, used, messages
                if on_progress:
                    await on_progress("Checking a workspace tool request", tool_hint=True)
                correction = False
                offered = {schema["function"]["name"] for schema in schemas}
                try:
                    preflight(calls, registry, offered, seen)
                    if not all(evidence.permits_target(c) for c in calls):
                        raise InferenceError(Failure.TOOL)
                except InferenceError as exc:
                    # A single omitted required field can be corrected before any executor runs.
                    call = calls[0]
                    tool = registry.get(call.name) if isinstance(call.name, str) else None
                    if (exc.code != Failure.MALFORMED or len(calls) != 1 or used or usage.corrections
                            or call.name not in offered or tool is None or call.arguments != {}
                            or not tool.parameters.get("required") or not isinstance(call.id, str)
                            or not call.id.strip() or call.id in seen):
                        raise
                    usage.corrections += 1
                    seen.add(call.id)
                    correction = True
                assistant["tool_calls"] = [{"id": c.id, "type": "function", "function": {
                    "name": c.name, "arguments": json.dumps(c.arguments, ensure_ascii=False)}} for c in calls]
                if correction:
                    messages.extend([assistant, {"role": "tool", "tool_call_id": call.id, "name": call.name,
                                     "content": "Validation failed before execution. Supply the required arguments."}])
                    continue
                messages.append(assistant)
                for call in calls:
                    # A local read may complete synchronously. Give cancellation a dispatch boundary.
                    await asyncio.sleep(0)
                    if monotonic() >= deadline:
                        raise InferenceError(Failure.TIMEOUT)
                    used.append(call.name)
                    usage.tools += 1
                    prior_reuses = reads.reused
                    report("tool_started")
                    result = await registry.execute(call.name, call.arguments)
                    if isinstance(result, ToolFailure):
                        usage.failed_operation = call.name
                        raise InferenceError(Failure.DENIED if isinstance(result, ToolDenied) else Failure.TOOL)
                    report("tool_completed")
                    usage.completed_tools += 1
                    evidence.observe(call, result, len(result) <= limits.observation_chars, reads.reused > prior_reuses)
                    if len(result) > limits.observation_chars:
                        marker = "\n[observation truncated]"
                        result = result[:limits.observation_chars - len(marker)] + marker
                    messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name, "content": result})
            raise InferenceError(Failure.BUDGET)
    except TimeoutError:
        raise InferenceError(Failure.TIMEOUT) from None
    finally:
        observed_reads.reset(receipt_token)
        usage.reused_reads = reads.reused
        usage.elapsed_ms = round(1000 * (monotonic() - start), 2)
