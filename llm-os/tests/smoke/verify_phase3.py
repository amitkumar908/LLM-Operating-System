"""Run the Windows Phase 3 suites using installed tools and disposable application data."""

import argparse
import ipaddress
import os
import socket
import sys
import tempfile
from pathlib import Path

SUITES = {
    "core": [],
    "review6": ["tests/test_phase6_independent.py"],
    "grounding": ["tests/test_phase61_grounding.py", "tests/test_phase6_final_grounding.py"],
    "phase6": ["tests/test_phase6_workflows.py"],
    "recovery": ["tests/smoke/phase6_crash.py", "tests/smoke/phase6_run_crash.py"],
    "phase5": ["tests/test_phase5_storage.py","tests/test_phase5_application.py","tests/test_phase5_review.py"],
    "permissions": ["tests/test_phase3_review.py", "tests/test_phase3_permissions.py"],
    "reliability": ["tests/test_phase41_reliability.py", "tests/test_phase42_sources.py", "tests/test_phase4_checkpoint.py"],
    "contracts": ["tests/test_phase4_inference.py", "tests/test_phase4_independent.py", "tests/test_tool_validation.py",
                  "tests/test_phase2_contracts.py"],
    "accessibility": ["tests/smoke/phase713.py"],
    "onboarding": ["tests/smoke/phase712.py"],
    "palette": ["tests/smoke/phase711.py"],
    "settings": ["tests/smoke/phase710.py"],
    "browser": ["tests/smoke/phase2.py"],
    "assistant": ["tests/smoke/phase705.py"],
    "approvals": ["tests/smoke/phase709.py"],
    "task-checklist": ["tests/smoke/phase708_checklist.py",
                       "tests/smoke/phase708.py::test_lost_submission_recovers_original_receipt_after_newer_admission",
                       "tests/smoke/phase709.py::test_linked_edit_close_monitor_lost_ack_and_explorer",
                       "tests/test_phase709_approvals.py::test_large_workspace_history_pagination_filters_and_isolation"],
    "tasks": ["tests/smoke/phase708.py"],
    "memory": ["tests/smoke/phase707.py"],
    "files": ["tests/smoke/phase706.py"],
    "mcp": ["tests/smoke/phase3_mcp.py"],
}


def loopback(host):
    if host is None or host in ("localhost", b"localhost"):
        return True
    if isinstance(host, bytes):
        host = host.decode("ascii")
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def isolate(profile, allow_children):
    keep = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "SystemDrive", "ProgramFiles",
            "ProgramFiles(x86)", "ProgramW6432", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
            "ProgramData", "ALLUSERSPROFILE", "PUBLIC", "USERNAME", "USERDOMAIN")
    platform_env = {k: os.environ[k] for k in keep if k in os.environ}
    os.environ.clear()
    os.environ.update(platform_env)
    folders = {"USERPROFILE": profile, "HOME": profile, "LOCALAPPDATA": profile / "AppData/Local",
               "APPDATA": profile / "AppData/Roaming", "TEMP": profile / "tmp", "TMP": profile / "tmp"}
    for name, folder in folders.items():
        folder.mkdir(parents=True, exist_ok=True)
        os.environ[name] = str(folder)
    tempfile.tempdir = str(folders["TEMP"])
    os.environ.update(PYTHON_DOTENV_DISABLED="1", PYTHONNOUSERSITE="1", LITELLM_LOCAL_MODEL_COST_MAP="True",
                      HF_HUB_OFFLINE="1", PIP_NO_INDEX="1", UV_OFFLINE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")

    def guard(event, args):
        if event == "socket.getaddrinfo" and not loopback(args[0]):
            raise RuntimeError("External name resolution is disabled")
        if event in ("socket.connect", "socket.sendto") and args[0].family in (socket.AF_INET, socket.AF_INET6):
            if not loopback(args[1][0]):
                raise RuntimeError("External network access is disabled")
        if not allow_children and event in ("subprocess.Popen", "os.system", "os.startfile"):
            raise RuntimeError("Core verification uses in-process adapters")

    sys.addaudithook(guard)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=SUITES, default="core", nargs="?")
    parser.add_argument("--reverse",action="store_true",help="Reverse pytest collection order")
    args = parser.parse_args()
    suite = args.suite
    backend = Path(__file__).resolve().parents[2]
    os.chdir(backend)
    sys.path.insert(0, str(backend))
    with tempfile.TemporaryDirectory(prefix="p3-") as directory:
        isolate(Path(directory), allow_children=suite in {"accessibility", "onboarding", "palette", "settings", "browser", "assistant", "files", "memory", "tasks", "task-checklist", "approvals", "mcp", "recovery"})
        import pytest

        class ReverseCollection:
            def pytest_collection_modifyitems(self, items):
                items.reverse()

        return pytest.main(["-p", "pytest_asyncio.plugin", "-p", "no:cacheprovider", "-q", "-rs",
                            "--tb=short", *SUITES[suite]], plugins=[ReverseCollection()] if args.reverse else [])


if __name__ == "__main__":
    raise SystemExit(main())
