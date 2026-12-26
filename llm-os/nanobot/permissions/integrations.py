"""Two owner-selectable integrations with fixed destinations and fixed operations."""
import asyncio
import json
import os
import sys
from contextlib import AsyncExitStack
from dataclasses import dataclass
from pathlib import Path

import httpx
from fastapi import HTTPException

from nanobot.config.schema import MCPServerConfig
from nanobot.permissions.policy import UncertainOutcomeError
from nanobot.permissions.workspace import OUTPUT
from nanobot.providers.base import LLMResponse, checked, visible_content
from nanobot.providers.errors import Failure, InferenceError


@dataclass(frozen=True)
class CloudDestination:
    provider: str
    model: str
    endpoint: str


CLOUD = CloudDestination("OpenAI", "gpt-4o-mini", "https://api.openai.com/v1/chat/completions")


class DeliveryUncertainError(HTTPException, UncertainOutcomeError):
    """The transport cannot confirm whether the provider processed this request."""


def active(state, name):
    return name in state.enabled and (name != "local-status" or state.connectors.get("local_status") == "connected")


async def enable(state, name, *, validate_owner):
    if active(state, name):
        return
    if name == "cloud":
        if not state.config_reader().providers.openai.api_key:
            raise HTTPException(409, "Configure a write-only OpenAI credential first")
    elif name == "local-status":
        if state.agent is None:
            raise HTTPException(503, "Local runtime unavailable")
        state.agent.tools.connected = False
        cfg = MCPServerConfig(type="stdio", command=sys.executable,
                              args=["-I", str(Path(__file__).with_name("status_connector.py").resolve())],
                              env={k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ},
                              tool_timeout=5)
        async with AsyncExitStack() as resources:
            try:
                async with asyncio.timeout(10):
                    states = await state.connector({"local_status": cfg}, state.agent.tools, resources)
            except Exception as exc:
                state.connectors["local_status"] = "unavailable"
                raise HTTPException(503, "Local status connector unavailable") from exc
            if states.get("local_status") != "connected":
                state.connectors["local_status"] = "unavailable"
                raise HTTPException(503, "Local status connector unavailable")
            validate_owner()
            # A failed child may be explicitly re-enabled. Own only the latest child stack.
            if state.status_resources is not None:
                await state.status_resources.aclose()
                validate_owner()
            state.status_resources = resources.pop_all()
            state.connectors = states  # The connector owner updates this map on failure and cleanup.
            state.agent.tools.connected = True
    else:
        raise HTTPException(403, "Unsupported integration")
    state.enabled.add(name)


async def send_document(state, text, key):
    if not key or "cloud" not in state.enabled:
        raise HTTPException(403, "Cloud transfer unavailable")
    try:
        async with asyncio.timeout(30), httpx.AsyncClient(transport=getattr(state, "cloud_transport", None),
                                                         trust_env=False, follow_redirects=False) as client:
            async with client.stream("POST", CLOUD.endpoint,
                                     headers={"Authorization": f"Bearer {key}", "Accept-Encoding": "identity"},
                                     json={"model": CLOUD.model, "max_tokens": 512,
                                           "messages": [{"role": "user", "content": text}]}) as response:
                response.raise_for_status()
                data = bytearray()
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise ValueError()
                async for chunk in response.aiter_raw():
                    if len(data) + len(chunk) > OUTPUT:
                        raise ValueError()
                    data.extend(chunk)
                choice = json.loads(data)["choices"][0]
                message = choice["message"]
                if not isinstance(choice, dict) or not isinstance(message, dict):
                    raise ValueError()
                if message.get("refusal"):
                    raise InferenceError(Failure.REFUSAL)
                answer = checked(LLMResponse(message.get("content"), finish_reason=choice.get("finish_reason")))
                return visible_content(answer.content)
    except InferenceError as exc:
        raise HTTPException(exc.status, str(exc), headers={"X-Agent-Error": exc.code.value}) from None
    except (httpx.HTTPError, TimeoutError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise DeliveryUncertainError(502, "Cloud operation failed. Delivery is uncertain.",
                                    headers={"X-Agent-Error": "uncertain"}) from exc
