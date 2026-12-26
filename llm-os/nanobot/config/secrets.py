"""Protect sensitive settings with Windows current-user DPAPI, inside the atomic JSON file."""
import base64
import ctypes
import json
import os
from ctypes import wintypes

MARKER = "$dpapiUser"
SECTIONS = ("providers", "channels", "tools")


def transform(data: bytes, *, decrypt=False) -> bytes:
    if os.name != "nt":
        raise OSError("Windows user secret storage is required")

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]

    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source, result = Blob(len(data), buffer), Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    function = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    function.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                         ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    function.restype = wintypes.BOOL
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise OSError("Windows user secret storage unavailable")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        free = ctypes.windll.kernel32.LocalFree
        free.argtypes = [ctypes.c_void_p]
        free.restype = ctypes.c_void_p
        free(result.data)


def seal(data, defaults):
    for section in SECTIONS:
        if data[section] != defaults[section]:
            protected = transform(json.dumps(data[section]).encode())
            data[section] = {MARKER: base64.b64encode(protected).decode("ascii")}
    return data


def unseal(data):
    for section in SECTIONS:
        value = data.get(section)
        if isinstance(value, dict) and MARKER in value:
            if set(value) != {MARKER} or not isinstance(value[MARKER], str):
                raise ValueError("Invalid protected settings section")
            data[section] = json.loads(transform(base64.b64decode(value[MARKER], validate=True), decrypt=True))
    return data
