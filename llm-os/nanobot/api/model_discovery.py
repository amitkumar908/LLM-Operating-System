"""Paired, explicit Ollama inventory. The only permitted requests read metadata."""

import asyncio
import os
import re
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Query, Request

from nanobot.api.security import require_owner

router = APIRouter()
BASE = "http://127.0.0.1:11434"
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_./:-]{0,254}")


def valid_name(value):
    return (
        isinstance(value, str)
        and NAME.fullmatch(value)
        and ".." not in value
        and "://" not in value
    )


def names(data):
    records = data.get("models") if isinstance(data, dict) else None
    if not isinstance(records, list) or len(records) > 1024:
        raise ValueError("Invalid model inventory")
    return {r["name"]: r for r in records if isinstance(r, dict) and valid_name(r.get("name"))}


def descriptor(value):
    return (
        value
        if isinstance(value, str) and len(value) <= 64 and re.fullmatch(r"[A-Za-z0-9. _+-]+", value)
        else None
    )


def free_memory():
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class Memory(ctypes.Structure):
        _fields_ = [
            ("length", wintypes.DWORD),
            ("load", wintypes.DWORD),
            *[
                (name, ctypes.c_ulonglong)
                for name in (
                    "total",
                    "available",
                    "page",
                    "free_page",
                    "virtual",
                    "free_virtual",
                    "extended",
                )
            ],
        ]

    info = Memory()
    info.length = ctypes.sizeof(info)
    return (
        info.available if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)) else None
    )


async def inventory(state, model=None):
    if model and not valid_name(model):
        raise HTTPException(422, "Invalid local model name")
    try:
        async with asyncio.timeout(5), state.inventory_client() as client:

            async def metadata(path, body=None):
                response = (
                    await client.post(BASE + path, json=body)
                    if body
                    else await client.get(BASE + path)
                )
                response.raise_for_status()
                return response.json()

            installed = names(await metadata("/api/tags"))
            try:
                loaded = names(await metadata("/api/ps"))
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code != 404:
                    raise
                loaded = None
            rows = []
            for name, record in installed.items():
                details = record.get("details") or {}
                size = record.get("size")
                rows.append(
                    dict(
                        name=name,
                        size=size if type(size) is int and size >= 0 else None,
                        parameters=descriptor(details.get("parameter_size")),
                        quantization=descriptor(details.get("quantization_level")),
                        loaded=name in loaded if loaded is not None else None,
                    )
                )
            tools = None
            if model in installed:
                detail = await metadata("/api/show", {"model": model})
                caps = detail.get("capabilities")
                if isinstance(caps, list):
                    tools = "tools" in caps and "completion" in caps
            return {
                "models": rows,
                "inspected": model,
                "declares_tools": tools,
                "available_ram": free_memory(),
            }
    except (TimeoutError, httpx.TimeoutException):
        raise HTTPException(504, "Ollama metadata check timed out") from None
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, OSError):
        raise HTTPException(
            503, "Ollama inventory unavailable at the fixed loopback endpoint"
        ) from None


@router.get("/settings/models")
async def models(
    request: Request, model: str | None = Query(None, min_length=1, max_length=255)
) -> dict[str, Any]:
    require_owner(request)
    result = await inventory(request.app.state, model)
    require_owner(request)
    return result
