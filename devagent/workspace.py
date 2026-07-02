"""Workspace and sandbox management for the developer agent."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Dict, List, Optional


class Workspace:
    """Manages the agent's working directory and file operations."""

    def __init__(self, base_path: str, agent_id: str = "devagent"):
        self.base_path = Path(base_path).resolve()
        self.agent_dir = self.base_path / ".devagent"
        self.tools_dir = self.agent_dir / "tools"
        self.state_path = self.agent_dir / "state.json"
        self.sandbox_dir = self.agent_dir / "sandbox"
        self._ensure_dirs()

    def _ensure_dirs(self) -> None:
        self.agent_dir.mkdir(parents=True, exist_ok=True)
        self.tools_dir.mkdir(parents=True, exist_ok=True)
        self.sandbox_dir.mkdir(parents=True, exist_ok=True)

    def resolve_path(self, relative: str) -> Path:
        """Resolve a path relative to the workspace base."""
        return (self.base_path / relative).resolve()

    def read_file(self, relative: str) -> Optional[str]:
        """Read a file from the workspace."""
        path = self.resolve_path(relative)
        if path.exists() and path.is_file():
            try:
                return path.read_text(errors="replace")
            except (UnicodeDecodeError, PermissionError):
                return None
        return None

    def write_file(self, relative: str, content: str) -> Path:
        """Write a file to the workspace, creating dirs as needed."""
        path = self.resolve_path(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def file_exists(self, relative: str) -> bool:
        return self.resolve_path(relative).exists()

    def list_files(self, relative: str = ".", extensions: Optional[List[str]] = None) -> List[str]:
        """List files in a directory, optionally filtered by extension."""
        dir_path = self.resolve_path(relative)
        if not dir_path.is_dir():
            return []
        results = []
        for item in sorted(dir_path.rglob("*")):
            if item.is_file():
                rel = str(item.relative_to(self.base_path))
                if extensions:
                    if item.suffix in extensions:
                        results.append(rel)
                else:
                    results.append(rel)
        return results

    def read_workspace_files(self, relative: str = ".", extensions: Optional[List[str]] = None) -> Dict[str, str]:
        """Read all matching files and return {relative_path: content}."""
        files = self.list_files(relative, extensions)
        result = {}
        for f in files:
            content = self.read_file(f)
            if content is not None:
                result[f] = content
        return result

    def save_tool(self, name: str, content: str, language: str = "python") -> Path:
        """Save a built tool to the tools directory."""
        ext = ".py" if language == "python" else ""
        return self.write_file(f".devagent/tools/{name}{ext}", content)

    def get_tool_path(self, name: str, language: str = "python") -> Path:
        ext = ".py" if language == "python" else ""
        return self.tools_dir / f"{name}{ext}"

    def clean_sandbox(self) -> None:
        """Remove all files in the sandbox."""
        if self.sandbox_dir.exists():
            shutil.rmtree(self.sandbox_dir)
            self.sandbox_dir.mkdir(parents=True, exist_ok=True)

    def copy_to_sandbox(self, relative: str) -> Optional[Path]:
        """Copy a workspace file to the sandbox for isolated testing."""
        src = self.resolve_path(relative)
        if not src.exists():
            return None
        dst = self.sandbox_dir / relative
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return dst

    def get_project_info(self) -> Dict[str, str]:
        """Gather basic project info."""
        info = {"workspace": str(self.base_path)}
        for name in ["README.md", "README.rst", "README.txt", "README"]:
            p = self.base_path / name
            if p.exists():
                info["readme"] = p.read_text()[:3000]
                break
        for name in ["requirements.txt", "setup.py", "pyproject.toml", "Pipfile"]:
            p = self.base_path / name
            if p.exists():
                info["config_" + name] = p.read_text()[:2000]
        python_files = self.list_files(extensions=[".py"])
        info["python_files"] = ", ".join(python_files[:50])
        return info
