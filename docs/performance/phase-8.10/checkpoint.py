"""Hash Git-visible public payloads, audit filenames/content, and test a manifest-only copy."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MANIFEST = HERE / "public-inventory.json"
RECEIPT = HERE / "clean-copy.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def paths():
    return sorted(
        set(
            git("ls-files", "-co", "--exclude-standard", "-z")
            .decode()
            .strip("\0")
            .split("\0")
        )
    )


def inventory():
    intake = json.loads((HERE / "intake.json").read_text(encoding="utf-8-sig"))
    old = {r["path"]: r["sha256"].lower() for r in intake["files"]}
    base = set(
        git("ls-tree", "-r", "--name-only", "-z", "HEAD")
        .decode()
        .strip("\0")
        .split("\0")
    )
    rows = []
    flags = {}
    oversized = []
    media = []
    changed_contact_files = []
    changed_credential_fields = []
    historical_contacts = []
    historical_literal_fields = []
    patterns = {
        "private_key": rb"-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----",
        "provider_credential": rb"(?:gh[pousr]_[A-Za-z0-9]{32,}|sk-(?:proj-)?[A-Za-z0-9_-]{32,}|AKIA[A-Z0-9]{16})",
        "local_profile": rb"(?:[A-Za-z]:[\\/]+Users[\\/]+(?!Public|user[\\/]|username|<|example)[A-Za-z0-9_.-]+[\\/])",
    }
    for name in paths():
        path = ROOT / name
        if path in (MANIFEST, RECEIPT):
            continue
        raw = path.read_bytes()
        changed = (
            name not in base
            or name in intake["untracked"]
            or any(row.split("\t")[-1] == name for row in intake["unstaged"])
        )
        if b"\x00" not in raw[:8192]:
            if re.search(rb"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", raw):
                (changed_contact_files if changed else historical_contacts).append(name)
            if re.search(
                rb"""["'](?:pairing_code|access_token|session_token|api_key|password)["']\s*:\s*["'][\w./+=-]{6,}["']""",
                raw,
                re.IGNORECASE,
            ):
                (
                    changed_credential_fields if changed else historical_literal_fields
                ).append(name)
        sha = hashlib.sha256(raw).hexdigest()
        rows.append(
            {
                "path": name,
                "type": path.suffix.lower() or "extensionless",
                "bytes": len(raw),
                "sha256": sha,
            }
        )
        if len(raw) > 2_000_000:
            oversized.append(name)
        if path.suffix.lower() in (
            ".png",
            ".jpg",
            ".gif",
            ".webp",
            ".jpeg",
            ".mp4",
            ".zip",
            ".trace",
        ):
            media.append({"path": name, "at_phase7": name in base})
        for label, pat in patterns.items():
            if re.search(pat, raw, re.IGNORECASE):
                flags.setdefault(label, []).append(name)
        if re.search(
            r"(?:^|/)(?:\.env(?:$|\.(?!example))|auth\.json|credentials\.json|node_modules|dist|\.venv|playwright_chromiumdev_profile[^/]*)($|/)|\.(?:db|sqlite3?|pem|pfx|key|log|bak)$",
            name,
            re.IGNORECASE,
        ):
            flags.setdefault("private_or_generated_filename", []).append(name)
    ignores = [
        ".env",
        "credentials.json",
        "os_frontend/dist/index.html",
        "llm-os/.venv/example",
        "os_frontend/node_modules/example",
        "private.sqlite3",
        "playwright_chromiumdev_profile-x/Default/Cookies",
    ]
    for name in ignores:
        assert (
            subprocess.run(
                ["git", "check-ignore", "-q", "--no-index", name], cwd=ROOT, check=False
            ).returncode
            == 0
        )
    result = {
        "head": git("rev-parse", "HEAD").decode().strip(),
        "branch": git("branch", "--show-current").decode().strip(),
        "payload": rows,
        "attestations_outside_payload": [
            p.relative_to(ROOT).as_posix() for p in (MANIFEST, RECEIPT)
        ],
        "scan_hits_paths_only": flags,
        "contact_review_paths": changed_contact_files,
        "literal_credential_field_review_paths": changed_credential_fields,
        "phase7_contact_review_paths": historical_contacts,
        "phase7_literal_field_review_paths": historical_literal_fields,
        "media": media,
        "over_2MB": oversized,
        "ignore_probes": ignores,
        "differences_from_intake": [
            r["path"] for r in rows if r["sha256"] != old.get(r["path"])
        ],
        "changed_vs_phase7": sorted(
            set(
                git("diff", "--name-only", "-z", "HEAD")
                .decode()
                .strip("\0")
                .split("\0")
            )
            | (set(paths()) - base)
            | {p.relative_to(ROOT).as_posix() for p in (MANIFEST, RECEIPT)}
        ),
        "staged": git("diff", "--cached", "--name-only").decode().splitlines(),
    }
    MANIFEST.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )


def verify(mode):
    manifest_digest = digest(MANIFEST)
    manifest = json.loads(MANIFEST.read_text(encoding="utf8"))
    assert manifest["head"] == "352747780fe7b05505c665f729536e5b795ddc22"
    rows = manifest["payload"]
    expected = {r["path"] for r in rows}
    assert set(paths()) - set(manifest["attestations_outside_payload"]) == expected
    with tempfile.TemporaryDirectory(prefix="phase8-public-") as directory:
        clean = Path(directory)
        for row in rows:
            src = ROOT / row["path"]
            dest = clean / row["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            assert digest(dest) == row["sha256"], row["path"]
        if mode == "verify":
            print("payload verified", len(rows))
            return
        means = {}
        env = {
            **os.environ,
            "npm_config_offline": "true",
            "UV_OFFLINE": "1",
            "UV_LINK_MODE": "copy",
            "PIP_NO_INDEX": "1",
        }

        def run(name, args, cwd=clean):
            result = subprocess.run(
                args,
                cwd=cwd,
                env=env,
                text=True,
                errors="replace",
                capture_output=True,
                check=False,
            )
            means[name] = {
                "exit": result.returncode,
                "test_counts": re.findall(
                    r"\d+ (?:passed|skipped|failed)", result.stdout
                )[-3:],
            }
            if result.returncode:
                print(name, result.stdout[-600:], result.stderr[-600:], flush=True)
            print(name, means[name], flush=True)

        for package in ("os_frontend", "llm-os/bridge"):
            shutil.copytree(
                ROOT / package / "node_modules", clean / package / "node_modules"
            )
            run(package + " build", ["npm.cmd", "run", "build"], clean / package)
        build = clean / "os_frontend/dist"
        files = [p for p in build.rglob("*") if p.is_file()]
        measured_build = ROOT / "os_frontend/dist"
        measured_assets = {
            p.relative_to(measured_build)
            for p in measured_build.rglob("*")
            if p.is_file()
        }
        assert files and all(
            digest(p) == digest(measured_build / p.relative_to(build)) for p in files
        )
        archived_chunks = measured_assets - {p.relative_to(build) for p in files}
        emitted_text = b"\n".join(
            p.read_bytes() for p in files if p.suffix in {".html", ".js", ".css"}
        )
        for chunk in archived_chunks:
            assert chunk.parent == Path("assets") and chunk.suffix == ".js"
            assert chunk.name.encode() not in emitted_text
        measured_entry = json.loads((HERE / "final/entry-bundles.json").read_text())[
            "phase8"
        ]["entry"]
        assert measured_entry in (build / "index.html").read_text(encoding="utf8")
        bundle_attestation = {
            "identical_output_files": len(files),
            "unreferenced_local_chunks_excluded": sorted(
                p.name for p in archived_chunks
            ),
            "entry_sha256": digest(build / measured_entry.lstrip("/")),
        }
        for suite in ("commands", "windows"):
            run(suite, ["npm.cmd", "run", "test:" + suite], clean / "os_frontend")
        py = [sys.executable, "-I", "-X", "utf8"]
        run("backend", [*py, "llm-os/tests/smoke/verify_phase3.py", "core"])
        run(
            "notice-order",
            ["node", "docs/performance/phase-8.10/notice-order.cjs", "after"],
        )
        proof = HERE / "qualification.json"
        review_documents = {
            "PHASE8_COMPLETION_REPORT.md",
            "PHASE8_INDEPENDENT_REVIEW.md",
            (HERE / "ACCEPTANCE.md").relative_to(ROOT).as_posix(),
            proof.relative_to(ROOT).as_posix(),
        }
        inputs = hashlib.sha256(
            json.dumps(
                [
                    (r["path"], r["sha256"])
                    for r in rows
                    if r["path"] not in review_documents
                ],
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf8")
        ).hexdigest()
        if mode == "confirm":
            earlier = json.loads(proof.read_text(encoding="utf8"))
            assert earlier["qualification_inputs_sha256"] == inputs
            assert all(item["exit"] == 0 for item in earlier["checks"].values())
            run(
                "approval_reentry",
                [*py, "docs/performance/phase-8.10/approval_reentry.py", "after"],
            )
            assert all(item["exit"] == 0 for item in means.values())
            assert digest(MANIFEST) == manifest_digest
            RECEIPT.write_text(
                json.dumps(
                    {
                        "manifest_sha256": manifest_digest,
                        "copied_and_hash_checked": len(rows),
                        "full_regression_receipt_sha256": digest(proof),
                        "qualification_inputs_sha256": inputs,
                        "production_bundle": bundle_attestation,
                        "final_copy_checks": means,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf8",
            )
            return
        for suite in [
            "permissions",
            "contracts",
            "reliability",
            "phase5",
            "phase6",
            "review6",
            "grounding",
            "recovery",
            "assistant",
            "files",
            "memory",
            "tasks",
            "task-checklist",
            "approvals",
            "settings",
            "palette",
            "onboarding",
            "browser",
            "accessibility",
        ]:
            run(suite, [*py, "llm-os/tests/smoke/verify_phase3.py", suite])
        run("wheel", [*py, "docs/performance/phase-8.02/wheel.py"])
        run("mcp", [*py, "llm-os/tests/smoke/verify_phase4_install.py", "mcp"])
        for suite in ("phase-7.03.1", "phase-7.04"):
            run(
                suite,
                [*py, "docs/ui-audit/" + suite + "/verify.py", "--workflows-only"],
            )
        for suite in (
            "layout",
            "production",
            "development",
            "handover-production",
            "handover-development",
            "eval",
        ):
            run(suite, [*py, "docs/performance/phase-8.04/checks.py", "8.10", suite])
        for script, args in (
            ("approval_reentry", ["after"]),
            ("journey_times", []),
            ("mixed_journey", []),
            ("quality", []),
            ("visibility", []),
        ):
            run(script, [*py, "docs/performance/phase-8.10/" + script + ".py", *args])
        assert digest(MANIFEST) == manifest_digest
        proof.write_text(
            json.dumps(
                {
                    "manifest_sha256": digest(MANIFEST),
                    "qualification_inputs_sha256": inputs,
                    "allowlisted_verdict_documents": sorted(review_documents),
                    "copied_and_hash_checked": len(rows),
                    "dependencies": "installed offline toolchain; source and both bundles from manifest copy",
                    "production_bundle": bundle_attestation,
                    "checks": means,
                    "tab_visibility": json.loads(
                        (
                            clean / "docs/performance/phase-8.10/visibility.json"
                        ).read_text()
                    )
                    if means["visibility"]["exit"] == 0
                    else None,
                    "timed_browser_journeys": json.loads(
                        (
                            clean / "docs/performance/phase-8.10/journey-times.json"
                        ).read_text()
                    ),
                    "frozen_case_results": json.loads(
                        (
                            clean / "docs/performance/phase-8.10/checks-eval.json"
                        ).read_text()
                    ),
                },
                indent=2,
            )
            + "\n",
            encoding="utf8",
        )
        assert all(r["exit"] == 0 for r in means.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inventory", "verify", "build", "confirm"])
    arg = parser.parse_args().action
    if arg == "inventory":
        inventory()
    else:
        verify(arg)
