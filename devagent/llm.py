"""LLM interface for the developer agent.

Uses local ollama via native API. Falls back to CLI if needed.
"""

from __future__ import annotations

import json
import subprocess
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional


class LLMClient:
    """Interface to an LLM for generating code, plans, and reasoning."""

    def __init__(
        self,
        model: str = "qwen3.5:latest",
        base_url: str = "http://localhost:11434",
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.max_tokens = max_tokens

    def _call_ollama_native(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """Call ollama's native /api/chat endpoint."""
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": kwargs.get("temperature", self.temperature),
                "num_predict": kwargs.get("max_tokens", self.max_tokens),
            },
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                content = result.get("message", {}).get("content", "")
                return content
        except (urllib.error.URLError, urllib.error.HTTPError, KeyError, json.JSONDecodeError) as e:
            raise RuntimeError(f"LLM API call failed: {e}")

    def _call_ollama_cli(self, prompt: str, **kwargs) -> str:
        """Fallback: call ollama via CLI."""
        cmd = ["ollama", "run", self.model]
        try:
            proc = subprocess.run(
                cmd,
                input=prompt.encode(),
                capture_output=True,
                timeout=300,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"ollama CLI failed: {proc.stderr.decode()}")
            return proc.stdout.decode()
        except FileNotFoundError:
            raise RuntimeError("ollama CLI not found. Install ollama or configure an API endpoint.")

    def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """Send a chat completion request."""
        try:
            return self._call_ollama_native(messages, **kwargs)
        except RuntimeError:
            if messages:
                prompt = "\n".join(
                    f"{m['role'].upper()}: {m['content']}" for m in messages
                )
            else:
                prompt = ""
            return self._call_ollama_cli(prompt, **kwargs)

    def generate(self, prompt: str, system: Optional[str] = None, **kwargs) -> str:
        """Simple prompt -> response generation."""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self.chat(messages, **kwargs)

    def generate_structured(self, prompt: str, schema: Dict[str, Any], system: Optional[str] = None) -> Dict[str, Any]:
        """Generate a response that conforms to a JSON schema."""
        schema_str = json.dumps(schema, indent=2)
        full_prompt = (
            f"{prompt}\n\n"
            f"You MUST respond with valid JSON matching this schema:\n{schema_str}\n\n"
            f"Return ONLY the JSON object, no markdown fences, no explanation."
        )
        response = self.generate(full_prompt, system=system)
        # Strip markdown fences if present
        response = response.strip()
        if response.startswith("```"):
            lines = response.split("\n")
            response = "\n".join(lines[1:])
            if response.endswith("```"):
                response = response[:-3]
            response = response.strip()
        return json.loads(response)

    def plan_tasks(self, goal_description: str, context: str = "") -> List[Dict[str, Any]]:
        """Use LLM to decompose a goal into small verifiable tasks."""
        system = (
            "You are a software engineering planner. Break goals into small, "
            "verifiable tasks. Each task should be completable in <5 minutes. "
            "Each task must have a clear verification command (a shell command "
            "that proves the task is done, like 'python3 -c \"import mymodule\"' "
            "or 'python3 myscript.py'). IMPORTANT: Always use 'python3' not 'python' "
            "in verification commands. Return at least one task."
        )
        schema = {
            "type": "object",
            "properties": {
                "tasks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "description": {"type": "string"},
                            "priority": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                            "depends_on": {"type": "array", "items": {"type": "string"}},
                            "verification_command": {"type": "string"},
                            "files_to_create": {"type": "array", "items": {"type": "string"}},
                            "files_to_modify": {"type": "array", "items": {"type": "string"}},
                        },
                        "required": ["title", "description", "verification_command"],
                    },
                },
            },
            "required": ["tasks"],
        }
        prompt = f"Goal: {goal_description}"
        if context:
            prompt += f"\n\nContext:\n{context}"
        return self.generate_structured(prompt, schema, system=system).get("tasks", [])

    def implement_task(
        self,
        task_title: str,
        task_description: str,
        workspace_path: str,
        existing_files: Dict[str, str],
        tools: List[Dict[str, Any]],
        context: str = "",
    ) -> Dict[str, Any]:
        """Use LLM to implement a task, returning code files to create/modify."""
        tools_desc = ""
        if tools:
            tools_desc = "\nAvailable tools you've built:\n"
            for t in tools:
                tools_desc += f"  - {t['name']}: {t['description']} (path: {t['path']})\n"

        existing_desc = ""
        if existing_files:
            existing_desc = "\nExisting files in workspace:\n"
            for path, content in existing_files.items():
                existing_desc += f"\n--- {path} ---\n{content[:2000]}\n"

        system = (
            "You are a senior software engineer. Implement the task described. "
            "Write clean, working Python code. Create files as needed. "
            "Always include a if __name__ == '__main__' guard for testability. "
            "Return the implementation as a list of file operations. "
            "IMPORTANT: Each file must have non-empty content. "
            "IMPORTANT: Use relative paths (just filename, not full /tmp/... paths)."
        )
        schema = {
            "type": "object",
            "properties": {
                "files": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"},
                            "action": {"type": "string", "enum": ["create", "modify"]},
                            "content": {"type": "string"},
                        },
                        "required": ["path", "action", "content"],
                    },
                },
                "summary": {"type": "string"},
                "verification_command": {"type": "string"},
            },
            "required": ["files", "summary"],
        }
        prompt = (
            f"Task: {task_title}\n"
            f"Description: {task_description}\n"
            f"Workspace: {workspace_path}\n"
            f"{tools_desc}"
            f"{existing_desc}"
        )
        if context:
            prompt += f"\n\nAdditional context:\n{context}"
        return self.generate_structured(prompt, schema, system=system)

    def research(self, query: str, codebase_context: str = "") -> Dict[str, Any]:
        """Use LLM to reason about a research query."""
        system = (
            "You are a research assistant for software engineering. "
            "Analyze the query, provide findings, and suggest implementations. "
            "Be concise and practical."
        )
        prompt = f"Research query: {query}"
        if codebase_context:
            prompt += f"\n\nCodebase context:\n{codebase_context}"
        schema = {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "findings": {"type": "array", "items": {"type": "string"}},
                "recommendations": {"type": "array", "items": {"type": "string"}},
                "relevant_files": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["summary", "findings"],
        }
        return self.generate_structured(prompt, schema, system=system)

    def build_tool_spec(self, tool_name: str, tool_purpose: str) -> Dict[str, Any]:
        """Use LLM to design a tool specification."""
        system = (
            "You are a tool designer for a developer agent. "
            "Design a reusable tool with a clear interface. "
            "The tool should be a Python script that can be run as a CLI."
        )
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "description": {"type": "string"},
                "language": {"type": "string"},
                "entry_point": {"type": "string"},
                "cli_args": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "type": {"type": "string"},
                            "required": {"type": "boolean"},
                            "help": {"type": "string"},
                        },
                    },
                },
                "dependencies": {"type": "array", "items": {"type": "string"}},
                "verification_command": {"type": "string"},
            },
            "required": ["name", "description", "entry_point", "verification_command"],
        }
        return self.generate_structured(
            f"Design a tool named '{tool_name}' that does: {tool_purpose}",
            schema,
            system=system,
        )
