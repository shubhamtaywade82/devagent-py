"""Verification engine for the developer agent.

Runs verification commands on tasks and tools to confirm they work.
Does not write test suites — it runs the actual implementations.
"""

from __future__ import annotations

import time
from typing import Dict, List, Optional

from .models import Task, TaskStatus, Tool, VerificationResult
from .runner import Runner


class Verifier:
    """Verifies task implementations by running their verification commands."""

    def __init__(self, runner: Runner):
        self.runner = runner

    def verify_task(self, task: Task) -> VerificationResult:
        """Run a task's verification command and return the result."""
        if not task.verification_command:
            return VerificationResult(
                passed=False,
                error="No verification command defined",
                details={"task_id": task.id},
            )

        # Normalize python -> python3 in verification commands
        cmd = task.verification_command.replace("python ", "python3 ").replace("python\"", "python3\"")

        start = time.time()
        result = self.runner.run(
            cmd,
            cwd=self.runner.cwd,
            timeout=60,
        )
        duration = time.time() - start

        passed = result.success
        return VerificationResult(
            passed=passed,
            output=result.stdout,
            error=result.stderr if not passed else "",
            duration=duration,
            details={
                "task_id": task.id,
                "command": task.verification_command,
                "returncode": result.returncode,
                "timed_out": result.timed_out,
            },
        )

    def verify_tool(self, tool: Tool) -> VerificationResult:
        """Verify a built tool works correctly."""
        if not tool.path.exists():
            return VerificationResult(
                passed=False,
                error=f"Tool file not found: {tool.path}",
            )

        # First check syntax
        syntax_result = self.runner.check_file_syntax(str(tool.path))
        if not syntax_result.success:
            return VerificationResult(
                passed=False,
                error=f"Syntax error in {tool.path}: {syntax_result.stderr}",
                details={"tool": tool.name, "syntax_check": True},
            )

        # Then run the tool's verification command if it has one
        verify_cmd = tool.metadata.get("verification_command", "")
        if verify_cmd:
            result = self.runner.run(verify_cmd, timeout=30)
            return VerificationResult(
                passed=result.success,
                output=result.stdout,
                error=result.stderr if not result.success else "",
                duration=result.duration,
                details={"tool": tool.name, "command": verify_cmd},
            )

        # Default: try importing it
        result = self.runner.run(
            f"python3 -c 'import importlib.util; spec = importlib.util.spec_from_file_location(\"test\", \"{tool.path}\"); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)'",
            timeout=15,
        )
        return VerificationResult(
            passed=result.success,
            output=result.stdout,
            error=result.stderr if not result.success else "",
            duration=result.duration,
            details={"tool": tool.name, "import_check": True},
        )

    def verify_all_tasks(self, tasks: List[Task]) -> Dict[str, VerificationResult]:
        """Verify all tasks and return results keyed by task ID."""
        results = {}
        for task in tasks:
            if task.status == TaskStatus.COMPLETED and task.verification_command:
                results[task.id] = self.verify_task(task)
        return results

    def e2e_verify(self, tasks: List[Task]) -> Dict[str, VerificationResult]:
        """End-to-end verification: run all completed tasks' verification commands again."""
        results = {}
        for task in tasks:
            if task.status == TaskStatus.COMPLETED and task.verification_command:
                result = self.verify_task(task)
                results[task.id] = result
        return results

    def diagnose_failure(self, task: Task, result: VerificationResult) -> str:
        """Use error output to create a diagnostic summary."""
        diagnostics = []
        if result.error:
            diagnostics.append(f"Error output:\n{result.error}")
        if result.output:
            diagnostics.append(f"Stdout:\n{result.output[:1000]}")
        if result.details.get("timed_out"):
            diagnostics.append("Command timed out - may need longer timeout or simpler verification")
        if result.details.get("returncode", 0) != 0:
            diagnostics.append(f"Exit code: {result.details['returncode']}")
        return "\n".join(diagnostics)
