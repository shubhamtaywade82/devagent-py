"""Task decomposition engine for the developer agent.

Takes high-level goals and breaks them into small, verifiable tasks.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from .llm import LLMClient
from .models import Goal, Task, TaskPriority, TaskStatus
from .workspace import Workspace


PRIORITY_MAP = {
    "low": TaskPriority.LOW,
    "medium": TaskPriority.MEDIUM,
    "high": TaskPriority.HIGH,
    "critical": TaskPriority.CRITICAL,
}


class Planner:
    """Decomposes goals into small, verifiable tasks."""

    def __init__(self, llm: LLMClient, workspace: Workspace):
        self.llm = llm
        self.workspace = workspace

    def decompose_goal(self, goal: Goal, context: str = "", max_retries: int = 3) -> List[Task]:
        """Break a goal into small, verifiable tasks. Retries if LLM returns empty."""
        project_info = self.workspace.get_project_info()
        project_context = "\n".join(f"{k}: {v}" for k, v in project_info.items())

        task_dicts = []
        for attempt in range(max_retries):
            task_dicts = self.llm.plan_tasks(
                goal.description,
                context=f"{project_context}\n\n{context}",
            )
            if task_dicts:
                break
            context += "\n\nIMPORTANT: You MUST return at least one task. The previous attempt returned 0 tasks."

        # Fallback: if LLM still returns nothing, create a single task
        if not task_dicts:
            task_dicts = [{
                "title": f"Implement: {goal.title}",
                "description": goal.description,
                "priority": "high",
                "verification_command": f"echo 'Task not yet implemented: {goal.title}'",
            }]

        tasks = []
        id_map = {}  # title -> assigned id for dependency resolution

        for i, td in enumerate(task_dicts):
            task = Task(
                title=td.get("title", f"Task {i+1}"),
                description=td.get("description", ""),
                priority=PRIORITY_MAP.get(td.get("priority", "medium"), TaskPriority.MEDIUM),
                verification_command=td.get("verification_command", ""),
                parent_id=goal.id,
                metadata={
                    "files_to_create": td.get("files_to_create", []),
                    "files_to_modify": td.get("files_to_modify", []),
                    "goal_id": goal.id,
                },
            )
            id_map[td.get("title", f"Task {i+1}")] = task.id
            tasks.append(task)

        # Resolve dependencies
        for i, td in enumerate(task_dicts):
            dep_titles = td.get("depends_on", [])
            for dep_title in dep_titles:
                if dep_title in id_map:
                    tasks[i].depends_on.append(id_map[dep_title])

        return tasks

    def create_goal(self, title: str, description: str) -> Goal:
        """Create a new goal."""
        return Goal(title=title, description=description)

    def reprioritize_tasks(self, tasks: List[Task], failed_task: Optional[Task] = None) -> List[Task]:
        """Re-prioritize tasks based on current state."""
        if failed_task:
            # Boost priority of the failed task for retry
            failed_task.priority = TaskPriority.HIGH

        # Sort by priority (highest first), then by dependency count (fewest deps first)
        return sorted(
            tasks,
            key=lambda t: (-t.priority.value, len(t.depends_on)),
        )

    def estimate_complexity(self, goal: Goal) -> Dict:
        """Estimate the complexity of a goal."""
        system = (
            "Estimate the complexity of a software engineering task. "
            "Return a JSON with: estimated_tasks (int), estimated_time_minutes (int), "
            "difficulty (easy/medium/hard), key_risks (list of strings)."
        )
        schema = {
            "type": "object",
            "properties": {
                "estimated_tasks": {"type": "integer"},
                "estimated_time_minutes": {"type": "integer"},
                "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"]},
                "key_risks": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["estimated_tasks", "estimated_time_minutes", "difficulty"],
        }
        return self.llm.generate_structured(
            f"Goal: {goal.title}\nDescription: {goal.description}",
            schema,
            system=system,
        )

    def suggest_next_task(self, tasks: List[Task]) -> Optional[Task]:
        """Suggest the next task to work on based on dependencies and priority."""
        pending = [t for t in tasks if t.status == TaskStatus.PENDING]

        # Filter to tasks whose dependencies are met
        ready = []
        for task in pending:
            deps_met = True
            for dep_id in task.depends_on:
                dep = next((t for t in tasks if t.id == dep_id), None)
                if dep is None or dep.status != TaskStatus.COMPLETED:
                    deps_met = False
                    break
            if deps_met:
                ready.append(task)

        if not ready:
            return None

        # Sort by priority
        ready.sort(key=lambda t: -t.priority.value)
        return ready[0]

    def get_task_context(self, task: Task, all_tasks: List[Task]) -> str:
        """Build context for a task including completed dependencies."""
        context_parts = []

        # Add completed dependency outputs
        for dep_id in task.depends_on:
            dep = next((t for t in all_tasks if t.id == dep_id), None)
            if dep and dep.status == TaskStatus.COMPLETED:
                context_parts.append(
                    f"Completed dependency '{dep.title}':\n"
                    f"  Files created: {dep.files_created}\n"
                    f"  Verification: {dep.verification_command}"
                )

        # Add sibling tasks status
        siblings = [t for t in all_tasks if t.parent_id == task.parent_id and t.id != task.id]
        if siblings:
            context_parts.append("Other tasks in this goal:")
            for s in siblings:
                context_parts.append(f"  [{s.status.value}] {s.title}")

        return "\n\n".join(context_parts)
