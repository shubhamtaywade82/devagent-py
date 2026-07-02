"""Core agent loop for the developer agent.

Orchestrates the full cycle: Goal → Plan → Research → Implement → Verify → Iterate.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

from .builder import Builder
from .llm import LLMClient
from .models import (
    AgentState,
    Goal,
    ResearchResult,
    Task,
    TaskStatus,
    Tool,
    VerificationResult,
)
from .planner import Planner
from .researcher import Researcher
from .runner import Runner
from .verifier import Verifier
from .workspace import Workspace


class Agent:
    """The main developer agent that orchestrates the full development cycle."""

    def __init__(
        self,
        workspace_path: str,
        model: str = "qwen3.5:latest",
        base_url: str = "http://localhost:11434",
        max_retries: int = 3,
        verbose: bool = True,
    ):
        self.workspace = Workspace(workspace_path)
        self.runner = Runner(cwd=workspace_path)
        self.llm = LLMClient(model=model, base_url=base_url)
        self.verifier = Verifier(self.runner)
        self.researcher = Researcher(self.llm, self.workspace)
        self.builder = Builder(self.llm, self.workspace, self.runner, self.verifier)
        self.planner = Planner(self.llm, self.workspace)

        self.state = AgentState.load(self.workspace.state_path)
        self.state.workspace_path = workspace_path
        self.max_retries = max_retries
        self.verbose = verbose

    def log(self, message: str, level: str = "INFO") -> None:
        """Print a log message."""
        if self.verbose:
            prefix = {
                "INFO": "\033[36m[INFO]\033[0m",
                "OK": "\033[32m[OK]\033[0m",
                "FAIL": "\033[31m[FAIL]\033[0m",
                "WARN": "\033[33m[WARN]\033[0m",
                "STEP": "\033[35m[STEP]\033[0m",
            }.get(level, "[LOG]")
            print(f"{prefix} {message}", file=sys.stderr)

    def save_state(self) -> None:
        """Persist agent state to disk."""
        self.state.save(self.workspace.state_path)

    def run_goal(self, goal_description: str, goal_title: Optional[str] = None) -> Goal:
        """Run a complete goal from start to finish."""
        title = goal_title or goal_description[:60]
        goal = self.planner.create_goal(title, goal_description)
        self.state.goals.append(goal)

        self.log(f"Starting goal: {title}", "STEP")

        # Research phase
        self.log("Researching...", "STEP")
        research = self.researcher.research(goal_description)
        self.state.research_history.append(research)
        self.log(f"Research summary: {research.summary[:200]}", "INFO")

        # Planning phase
        self.log("Planning tasks...", "STEP")
        tasks = self.planner.decompose_goal(goal, context=research.summary)
        self.state.tasks.extend(tasks)
        goal.task_ids = [t.id for t in tasks]
        self.log(f"Created {len(tasks)} tasks", "INFO")

        for i, task in enumerate(tasks):
            self.log(f"  {i+1}. {task.title} [{task.priority.name}]", "INFO")

        self.save_state()

        # Execute tasks
        self.execute_pending_tasks(goal)

        # Check if goal is complete
        if not goal.task_ids:
            self.log(f"Goal has no tasks - cannot complete: {title}", "WARN")
        else:
            all_done = all(
                (t := self.state.get_task(tid)) is not None and t.status == TaskStatus.COMPLETED
                for tid in goal.task_ids
            )
            if all_done:
                goal.completed = True
                goal.completed_at = time.time()
                self.log(f"Goal completed: {title}", "OK")

                # E2E verification
                self.log("Running E2E verification...", "STEP")
                e2e_tasks = [t for tid in goal.task_ids if (t := self.state.get_task(tid)) is not None]
                e2e_results = self.verifier.e2e_verify(e2e_tasks)
                all_passed = all(r.passed for r in e2e_results.values())
                if all_passed:
                    self.log("E2E verification PASSED", "OK")
                else:
                    failed = [tid for tid, r in e2e_results.items() if not r.passed]
                    self.log(f"E2E verification FAILED for tasks: {failed}", "FAIL")
            else:
                self.log(f"Goal partially completed: {title}", "WARN")

        self.save_state()
        return goal

    def execute_pending_tasks(self, goal: Optional[Goal] = None) -> None:
        """Execute all pending tasks whose dependencies are met."""
        max_iterations = self.state.max_iterations

        while self.state.iteration < max_iterations:
            self.state.iteration += 1

            # Find next task
            if goal:
                tasks = [t for tid in goal.task_ids if (t := self.state.get_task(tid)) is not None]
            else:
                tasks = self.state.tasks

            next_task = self.planner.suggest_next_task(tasks)
            if next_task is None:
                self.log("No more tasks to execute", "INFO")
                break

            self.execute_task(next_task)
            self.save_state()

    def execute_task(self, task: Task, retry_count: int = 0) -> bool:
        """Execute a single task with retries."""
        self.log(f"Executing: {task.title}", "STEP")
        task.status = TaskStatus.IN_PROGRESS

        # Get context
        context = self.planner.get_task_context(task, self.state.tasks)

        # Get existing files
        existing_files = self.workspace.read_workspace_files()

        # Get available tools
        tools = [t.to_dict() for t in self.state.tools]

        for attempt in range(self.max_retries):
            self.log(f"  Attempt {attempt + 1}/{self.max_retries}", "INFO")

            # Implement
            try:
                result = self.llm.implement_task(
                    task.title,
                    task.description,
                    str(self.workspace.base_path),
                    existing_files,
                    tools,
                    context=context,
                )
            except Exception as e:
                self.log(f"  LLM error: {e}", "FAIL")
                task.status = TaskStatus.FAILED
                task.result = VerificationResult(
                    passed=False,
                    error=str(e),
                    details={"attempt": attempt, "error_type": "llm_error"},
                )
                continue

            # Write files
            files_created = []
            for file_op in result.get("files", []):
                path = file_op.get("path", "")
                action = file_op.get("action", "create")
                content = file_op.get("content", "")

                if action == "create" or action == "modify":
                    if not path:
                        self.log("  WARN: LLM returned file op with empty path, skipping", "WARN")
                        continue
                    if not content:
                        self.log(f"  WARN: LLM returned empty content for {path}, skipping", "WARN")
                        continue
                    self.workspace.write_file(path, content)
                    files_created.append(path)
                    self.log(f"  Created: {path}", "INFO")

            # Verify files were actually written
            if not files_created:
                self.log("  FAIL: No files were created by LLM", "FAIL")
                task.status = TaskStatus.FAILED
                task.result = VerificationResult(
                    passed=False,
                    error="LLM did not produce any file operations",
                    details={"attempt": attempt},
                )
                context += "\n\nPrevious attempt failed: You did not return any files. You MUST return file operations in the 'files' array."
                continue

            task.files_created = files_created
            task.implementation = result.get("summary", "")

            # Use verification command from LLM if it provided one
            if result.get("verification_command"):
                task.verification_command = result["verification_command"]

            # Verify
            self.log(f"  Verifying: {task.verification_command}", "INFO")
            verify_result = self.verifier.verify_task(task)
            task.result = verify_result

            if verify_result.passed:
                task.status = TaskStatus.COMPLETED
                task.completed_at = time.time()
                self.log(f"  Task PASSED: {task.title}", "OK")
                return True
            else:
                self.log(f"  Task FAILED: {task.title}", "FAIL")
                diagnostics = self.verifier.diagnose_failure(task, verify_result)
                self.log(f"  Diagnostics: {diagnostics[:300]}", "FAIL")

                # Use diagnostics for next attempt context
                context += f"\n\nPrevious attempt failed:\n{diagnostics}"

        # All retries exhausted
        task.status = TaskStatus.FAILED
        self.log(f"  Task FAILED after {self.max_retries} attempts: {task.title}", "FAIL")
        return False

    def build_tool(self, name: str, purpose: str) -> Tool:
        """Build a tool and register it."""
        self.log(f"Building tool: {name}", "STEP")
        tool = self.builder.build_and_verify(name, purpose)
        self.state.add_tool(tool)
        self.save_state()

        if tool.metadata.get("verification_failed"):
            self.log(f"Tool built but verification failed: {name}", "WARN")
        else:
            self.log(f"Tool built successfully: {name}", "OK")

        return tool

    def research(self, query: str) -> ResearchResult:
        """Perform research and store results."""
        self.log(f"Researching: {query}", "STEP")
        result = self.researcher.research(query)
        self.state.research_history.append(result)
        self.save_state()
        self.log(f"Research complete: {result.summary[:200]}", "OK")
        return result

    def get_status(self) -> Dict:
        """Get current agent status."""
        return {
            "iteration": self.state.iteration,
            "goals": len(self.state.goals),
            "completed_goals": sum(1 for g in self.state.goals if g.completed),
            "tasks": len(self.state.tasks),
            "completed_tasks": len(self.state.get_completed_tasks()),
            "failed_tasks": len(self.state.get_failed_tasks()),
            "pending_tasks": len(self.state.get_pending_tasks()),
            "tools": len(self.state.tools),
            "research_queries": len(self.state.research_history),
        }

    def print_status(self) -> None:
        """Print a formatted status report."""
        status = self.get_status()
        print("\n=== DevAgent Status ===")
        print(f"Iteration: {status['iteration']}")
        print(f"Goals: {status['completed_goals']}/{status['goals']} completed")
        print(f"Tasks: {status['completed_tasks']}/{status['tasks']} completed, {status['failed_tasks']} failed, {status['pending_tasks']} pending")
        print(f"Tools: {status['tools']}")
        print(f"Research queries: {status['research_queries']}")
        print("=======================\n")

        # Show task details
        for task in self.state.tasks:
            status_icon = {"completed": "✓", "failed": "✗", "in_progress": "…", "pending": "·"}.get(
                task.status.value, "?"
            )
            print(f"  [{status_icon}] {task.title}")
            if task.result and not task.result.passed:
                print(f"      Error: {task.result.error[:100]}")
