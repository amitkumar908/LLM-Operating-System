"""Read aggregate counters only for our own process or a CDP-reported child PID."""

import ctypes
import os
from ctypes import wintypes


def memory(pid=None):
    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("faults", wintypes.DWORD),
            ("peak", ctypes.c_size_t),
            ("working", ctypes.c_size_t),
            ("rest", ctypes.c_size_t * 6),
            ("private", ctypes.c_size_t),
        ]

    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(0x0410, False, pid or os.getpid())
    if not handle:
        raise ctypes.WinError()
    try:
        c = Counters()
        c.cb = ctypes.sizeof(c)
        if not ctypes.windll.psapi.GetProcessMemoryInfo(
            wintypes.HANDLE(handle), ctypes.byref(c), c.cb
        ):
            raise ctypes.WinError()
        return {"working_set_bytes": c.working, "private_bytes": c.private}
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))
