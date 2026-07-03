"""Self-tool-building capability for the developer agent.

The agent can design, generate, and verify its own tools.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Dict, List, Optional

from .llm import LLMClient
from .models import Tool, VerificationResult
from .runner import Runner
from .verifier import Verifier
from .workspace import Workspace


class Builder:
    """Builds tools that the agent can use for future tasks."""

    def __init__(self, llm: LLMClient, workspace: Workspace, runner: Runner, verifier: Verifier):
        self.llm = llm
        self.workspace = workspace
        self.runner = runner
        self.verifier = verifier

    def design_tool(self, name: str, purpose: str) -> Dict:
        """Use LLM to design a tool specification."""
        return self.llm.build_tool_spec(name, purpose)

    def generate_tool(self, name: str, purpose: str, spec: Optional[Dict] = None) -> Tool:
        """Generate a tool from a specification."""
        if spec is None:
            spec = self.design_tool(name, purpose)

        system = (
            "You are a tool developer. Generate a complete, working Python script "
            "that can be run as a CLI tool. Include:\n"
            "- argparse for CLI arguments\n"
            "- A main() function\n"
            "- if __name__ == '__main__' guard\n"
            "- Proper error handling\n"
            "- Clear docstring\n"
            "Return ONLY the Python code, no markdown fences."
        )

        prompt = (
            f"Tool name: {spec.get('name', name)}\n"
            f"Description: {spec.get('description', purpose)}\n"
            f"Entry point: {spec.get('entry_point', 'main()')}\n"
            f"CLI arguments: {spec.get('cli_args', [])}\n"
            f"Dependencies: {spec.get('dependencies', [])}\n"
        )

        code = self.llm.generate(prompt, system=system)

        # Strip markdown fences if present
        code = code.strip()
        if code.startswith("```"):
            lines = code.split("\n")
            code = "\n".join(lines[1:])
            if code.endswith("```"):
                code = code[:-3]
            code = code.strip()

        # Save the tool
        tool_path = self.workspace.save_tool(name, code)

        tool = Tool(
            name=name,
            description=spec.get("description", purpose),
            path=tool_path,
            language="python",
            schema=spec,
            metadata={
                "verification_command": spec.get("verification_command", ""),
                "generated_at": time.time(),
            },
        )

        return tool

    def build_and_verify(self, name: str, purpose: str, max_retries: int = 3) -> Tool:
        """Build a tool and verify it works, retrying on failure."""
        last_error = ""
        tool = Tool(name=name, description=purpose, path=Path(""))  # placeholder

        for attempt in range(max_retries):
            context = ""
            if last_error:
                context = f"\n\nPrevious attempt failed with error:\n{last_error}\nFix this issue."

            tool = self.generate_tool(name, purpose)

            # Verify syntax first
            syntax_result = self.runner.check_file_syntax(str(tool.path))
            if not syntax_result.success:
                last_error = syntax_result.stderr
                continue

            # Try to run verification command
            verify_cmd = tool.metadata.get("verification_command", "")
            if verify_cmd:
                result = self.runner.run(verify_cmd, timeout=30)
                if result.success:
                    return tool
                last_error = f"Exit code {result.returncode}\n{result.stderr}\n{result.stdout}"
            else:
                # Just try importing
                result = self.runner.run(
                    f"python3 -c 'import importlib.util; spec = importlib.util.spec_from_file_location(\"test\", \"{tool.path}\"); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)'",
                    timeout=15,
                )
                if result.success:
                    return tool
                last_error = result.stderr

        # All retries failed - return tool anyway but mark it
        tool.metadata["verification_failed"] = True
        tool.metadata["last_error"] = last_error
        return tool

    def upgrade_tool(self, tool: Tool, new_purpose: str) -> Tool:
        """Upgrade an existing tool with new functionality."""
        existing_code = self.workspace.read_file(str(tool.path.relative_to(self.workspace.base_path)))
        if not existing_code:
            return self.generate_tool(tool.name, new_purpose)

        system = (
            "You are a tool developer. Upgrade the following Python tool "
            "with new functionality. Preserve existing working code and add the new features.\n"
            "Return ONLY the updated Python code, no markdown fences."
        )

        prompt = (
            f"Existing tool: {tool.name}\n"
            f"Description: {tool.description}\n"
            f"New requirements: {new_purpose}\n\n"
            f"Current code:\n```python\n{existing_code}\n```"
        )

        code = self.llm.generate(prompt, system=system)

        # Strip markdown fences
        code = code.strip()
        if code.startswith("```"):
            lines = code.split("\n")
            code = "\n".join(lines[1:])
            if code.endswith("```"):
                code = code[:-3]
            code = code.strip()

        tool_path = self.workspace.save_tool(tool.name, code)
        tool.path = tool_path
        tool.description = new_purpose
        tool.version = f"{tool.version}.1"
        tool.metadata["upgraded_at"] = time.time()

        return tool

    def list_tools(self) -> List[Tool]:
        """List all tools in the workspace."""
        tools = []
        tools_dir = self.workspace.tools_dir
        if tools_dir.exists():
            for f in sorted(tools_dir.glob("*.py")):
                content = f.read_text()
                # Extract docstring as description
                description = ""
                if content.startswith('"""'):
                    end = content.find('"""', 3)
                    if end != -1:
                        description = content[3:end].strip().split("\n")[0]

                tools.append(Tool(
                    name=f.stem,
                    description=description or f"Tool at {f}",
                    path=f,
                ))
        return tools

    def get_tool_code(self, name: str) -> Optional[str]:
        """Get the source code of a tool."""
        path = self.workspace.get_tool_path(name)
        if path.exists():
            return path.read_text()
        return None
