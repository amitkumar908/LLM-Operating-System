"""File system tools: read, write, edit."""

import difflib
import hashlib
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from nanobot.agent.tools.base import Tool
from nanobot.permissions.workspace import OUTPUT, PROCESS, Workspace


@dataclass
class ObservedReads:
    """Version receipts only, scoped to a single agent turn."""
    complete_limit: int
    versions: dict = field(default_factory=dict)
    reused: int = 0


observed_reads: ContextVar[ObservedReads | None] = ContextVar("observed_reads", default=None)
# Optional saved-turn provenance, calculated from bytes already read through the boundary.
saved_versions: ContextVar[dict | None] = ContextVar("saved_versions", default=None)


def _resolve_path(
    path: str, workspace: Path | None = None, allowed_dir: Path | None = None
) -> Path:
    """Resolve path against workspace (if relative) and enforce directory restriction."""
    if allowed_dir:
        return Workspace(allowed_dir).path(path, missing=True)
    return ((workspace or Path.cwd()) / path).resolve()


class ReadFileTool(Tool):
    """Tool to read file contents."""

    _MAX_CHARS = 128_000  # ~128 KB — prevents OOM from reading huge files into LLM context

    def __init__(self, workspace: Path | None = None, allowed_dir: Path | None = None, *, boundary=None):
        root = allowed_dir or workspace
        self.boundary = boundary if boundary is not None else (Workspace(root) if root else None)

    @property
    def name(self) -> str:
        return "read_file"

    @property
    def description(self) -> str:
        return "Read one workspace file."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Exact relative path of the requested file."}},
            "required": ["path"],
        }

    async def _execute(self, path: str, **kwargs: Any) -> str:
        if self.boundary is None:
            raise PermissionError()
        history = observed_reads.get()
        if history is None:
            return self.boundary.read(path, PROCESS).decode("utf-8")[:OUTPUT]
        data = self.boundary.read(path, PROCESS, observed=history.versions, complete_limit=min(history.complete_limit, OUTPUT))
        if data is None:
            history.reused += 1
            return "Already read and unchanged. Use the earlier observation to answer."
        text = data.decode("utf-8")[:OUTPUT]
        versions = saved_versions.get()
        if versions is not None:
            relative = self.boundary.path(path).relative_to(self.boundary.root).as_posix()
            versions[relative] = hashlib.sha256(data).hexdigest()
        return text


class WriteFileTool(Tool):
    """Tool to write content to a file."""

    def __init__(self, workspace: Path | None = None, allowed_dir: Path | None = None):
        self._workspace = workspace
        self._allowed_dir = allowed_dir

    @property
    def name(self) -> str:
        return "write_file"

    @property
    def description(self) -> str:
        return "Write content to a file at the given path. Creates parent directories if needed."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "The file path to write to"},
                "content": {"type": "string", "description": "The content to write"},
            },
            "required": ["path", "content"],
        }

    async def _execute(self, path: str, content: str, **kwargs: Any) -> str:
        try:
            file_path = _resolve_path(path, self._workspace, self._allowed_dir)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding="utf-8")
            return f"Successfully wrote {len(content)} bytes to {file_path}"
        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"Error writing file: {str(e)}"


class EditFileTool(Tool):
    """Tool to edit a file by replacing text."""

    def __init__(self, workspace: Path | None = None, allowed_dir: Path | None = None):
        self._workspace = workspace
        self._allowed_dir = allowed_dir

    @property
    def name(self) -> str:
        return "edit_file"

    @property
    def description(self) -> str:
        return "Edit a file by replacing old_text with new_text. The old_text must exist exactly in the file."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "The file path to edit"},
                "old_text": {"type": "string", "description": "The exact text to find and replace"},
                "new_text": {"type": "string", "description": "The text to replace with"},
            },
            "required": ["path", "old_text", "new_text"],
        }

    async def _execute(self, path: str, old_text: str, new_text: str, **kwargs: Any) -> str:
        try:
            file_path = _resolve_path(path, self._workspace, self._allowed_dir)
            if not file_path.exists():
                return f"Error: File not found: {path}"

            content = file_path.read_text(encoding="utf-8")

            if old_text not in content:
                return self._not_found_message(old_text, content, path)

            # Count occurrences
            count = content.count(old_text)
            if count > 1:
                return f"Warning: old_text appears {count} times. Please provide more context to make it unique."

            new_content = content.replace(old_text, new_text, 1)
            file_path.write_text(new_content, encoding="utf-8")

            return f"Successfully edited {file_path}"
        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"Error editing file: {str(e)}"

    @staticmethod
    def _not_found_message(old_text: str, content: str, path: str) -> str:
        """Build a helpful error when old_text is not found."""
        lines = content.splitlines(keepends=True)
        old_lines = old_text.splitlines(keepends=True)
        window = len(old_lines)

        best_ratio, best_start = 0.0, 0
        for i in range(max(1, len(lines) - window + 1)):
            ratio = difflib.SequenceMatcher(None, old_lines, lines[i : i + window]).ratio()
            if ratio > best_ratio:
                best_ratio, best_start = ratio, i

        if best_ratio > 0.5:
            diff = "\n".join(
                difflib.unified_diff(
                    old_lines,
                    lines[best_start : best_start + window],
                    fromfile="old_text (provided)",
                    tofile=f"{path} (actual, line {best_start + 1})",
                    lineterm="",
                )
            )
            return f"Error: old_text not found in {path}.\nBest match ({best_ratio:.0%} similar) at line {best_start + 1}:\n{diff}"
        return (
            f"Error: old_text not found in {path}. No similar text found. Verify the file content."
        )


class ListDirTool(Tool):
    """Tool to list directory contents."""

    def __init__(self, workspace: Path | None = None, allowed_dir: Path | None = None, *, boundary=None):
        root = allowed_dir or workspace
        self.boundary = boundary if boundary is not None else (Workspace(root) if root else None)

    @property
    def name(self) -> str:
        return "list_dir"

    @property
    def description(self) -> str:
        return "List names in a workspace directory."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Use '.' for this folder, or a named relative directory."}},
            "required": ["path"],
        }

    async def _execute(self, path: str, **kwargs: Any) -> str:
        if self.boundary is None:
            raise PermissionError()
        names = [item.name for item, _ in self.boundary.entries(path)]
        return "\n".join(names) or "Directory is empty"
