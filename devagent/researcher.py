"""Research capability for the developer agent.

Combines LLM reasoning with codebase exploration.
"""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path
from typing import Dict, List, Optional

from .llm import LLMClient
from .models import ResearchResult
from .workspace import Workspace


class Researcher:
    """Researches by combining LLM reasoning with codebase exploration."""

    def __init__(self, llm: LLMClient, workspace: Workspace):
        self.llm = llm
        self.workspace = workspace

    def explore_codebase(self, pattern: str = "*", max_files: int = 50) -> Dict[str, str]:
        """Explore the codebase by reading files matching a pattern."""
        files = self.workspace.list_files()
        matched = []
        for f in files:
            if fnmatch.fnmatch(f, pattern):
                matched.append(f)
            if len(matched) >= max_files:
                break

        contents = {}
        for f in matched:
            content = self.workspace.read_file(f)
            if content is not None:
                # Truncate large files
                contents[f] = content[:5000]
        return contents

    def grep_codebase(self, query: str, extensions: Optional[List[str]] = None) -> List[Dict[str, str]]:
        """Search codebase for a pattern."""
        if extensions is None:
            extensions = [".py", ".js", ".ts", ".rb", ".go", ".rs"]

        files = self.workspace.list_files(extensions=extensions)
        results = []
        for f in files:
            content = self.workspace.read_file(f)
            if content and query.lower() in content.lower():
                # Find matching lines
                lines = content.split("\n")
                matching_lines = []
                for i, line in enumerate(lines, 1):
                    if query.lower() in line.lower():
                        matching_lines.append({"line_num": i, "line": line.strip()})
                results.append({"file": f, "matches": matching_lines[:10]})
        return results

    def research(self, query: str, explore_pattern: Optional[str] = None) -> ResearchResult:
        """Perform research on a query, combining LLM and codebase exploration."""
        # Gather codebase context
        codebase_context = ""
        if explore_pattern:
            files = self.explore_codebase(explore_pattern)
            if files:
                codebase_context = "\n\nCodebase files:\n"
                for path, content in files.items():
                    codebase_context += f"\n--- {path} ---\n{content[:3000]}\n"
        else:
            # Auto-discover relevant files
            project_info = self.workspace.get_project_info()
            codebase_context = f"\nProject info: {project_info}"

        # Ask LLM to reason about it
        result = self.llm.research(query, codebase_context=codebase_context)

        # Build the ResearchResult
        research = ResearchResult(
            query=query,
            summary=result.get("summary", ""),
            findings=result.get("findings", []),
            codebase_files=result.get("relevant_files", []),
        )

        return research

    def find_related_files(self, file_path: str) -> List[str]:
        """Find files related to a given file (imports, same directory, etc.)"""
        content = self.workspace.read_file(file_path)
        if not content:
            return []

        related = set()
        # Find imports
        for line in content.split("\n"):
            stripped = line.strip()
            if stripped.startswith("from ") or stripped.startswith("import "):
                # Extract module name
                parts = stripped.split()
                if len(parts) >= 2:
                    module = parts[1].split(".")[0]
                    # Look for matching files
                    for f in self.workspace.list_files(extensions=[".py"]):
                        basename = Path(f).stem
                        if basename == module or module in f:
                            related.add(f)

        # Also include files in same directory
        dir_path = str(Path(file_path).parent)
        for f in self.workspace.list_files(extensions=[".py"]):
            if f.startswith(dir_path) and f != file_path:
                related.add(f)

        return sorted(related)

    def summarize_file(self, file_path: str) -> str:
        """Generate a summary of a file using LLM."""
        content = self.workspace.read_file(file_path)
        if not content:
            return f"File not found: {file_path}"

        prompt = (
            f"Summarize the following Python file concisely. "
            f"Include: purpose, main classes/functions, dependencies.\n\n"
            f"File: {file_path}\n"
            f"```python\n{content[:4000]}\n```"
        )
        return self.llm.generate(prompt, system="You are a code analyst. Be concise.")
