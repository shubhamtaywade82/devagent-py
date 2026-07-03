"""Data models for the developer agent."""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional


class TaskStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class TaskPriority(Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class Tool:
    """A tool the agent has built or discovered."""
    name: str
    description: str
    path: Path
    language: str = "python"
    version: str = "1.0.0"
    schema: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "path": str(self.path),
            "language": self.language,
            "version": self.version,
            "schema": self.schema,
            "created_at": self.created_at,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Tool":
        return cls(
            name=d["name"],
            description=d["description"],
            path=Path(d["path"]),
            language=d.get("language", "python"),
            version=d.get("version", "1.0.0"),
            schema=d.get("schema", {}),
            created_at=d.get("created_at", time.time()),
            metadata=d.get("metadata", {}),
        )


@dataclass
class VerificationResult:
    """Result of verifying a task or tool."""
    passed: bool
    output: str = ""
    error: str = ""
    duration: float = 0.0
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "output": self.output,
            "error": self.error,
            "duration": self.duration,
            "details": self.details,
        }


@dataclass
class Task:
    """A small, verifiable unit of work."""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    title: str = ""
    description: str = ""
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.MEDIUM
    parent_id: Optional[str] = None
    subtask_ids: List[str] = field(default_factory=list)
    depends_on: List[str] = field(default_factory=list)
    result: Optional[VerificationResult] = None
    implementation: str = ""
    verification_command: str = ""
    files_created: List[str] = field(default_factory=list)
    files_modified: List[str] = field(default_factory=list)
    tools_used: List[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status.value,
            "priority": self.priority.value,
            "parent_id": self.parent_id,
            "subtask_ids": self.subtask_ids,
            "depends_on": self.depends_on,
            "result": self.result.to_dict() if self.result else None,
            "implementation": self.implementation,
            "verification_command": self.verification_command,
            "files_created": self.files_created,
            "files_modified": self.files_modified,
            "tools_used": self.tools_used,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Task":
        return cls(
            id=d["id"],
            title=d["title"],
            description=d["description"],
            status=TaskStatus(d["status"]),
            priority=TaskPriority(d["priority"]),
            parent_id=d.get("parent_id"),
            subtask_ids=d.get("subtask_ids", []),
            depends_on=d.get("depends_on", []),
            result=VerificationResult(**d["result"]) if d.get("result") else None,
            implementation=d.get("implementation", ""),
            verification_command=d.get("verification_command", ""),
            files_created=d.get("files_created", []),
            files_modified=d.get("files_modified", []),
            tools_used=d.get("tools_used", []),
            created_at=d.get("created_at", time.time()),
            completed_at=d.get("completed_at"),
            metadata=d.get("metadata", {}),
        )


@dataclass
class Goal:
    """A high-level goal the agent is working toward."""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    title: str = ""
    description: str = ""
    task_ids: List[str] = field(default_factory=list)
    completed: bool = False
    created_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "task_ids": self.task_ids,
            "completed": self.completed,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Goal":
        return cls(
            id=d["id"],
            title=d["title"],
            description=d["description"],
            task_ids=d.get("task_ids", []),
            completed=d.get("completed", False),
            created_at=d.get("created_at", time.time()),
            completed_at=d.get("completed_at"),
            metadata=d.get("metadata", {}),
        )


@dataclass
class ResearchResult:
    """Result of a research query."""
    query: str
    sources: List[Dict[str, Any]] = field(default_factory=list)
    summary: str = ""
    findings: List[str] = field(default_factory=list)
    codebase_files: List[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "sources": self.sources,
            "summary": self.summary,
            "findings": self.findings,
            "codebase_files": self.codebase_files,
            "created_at": self.created_at,
        }


@dataclass
class AgentState:
    """Persisted state of the agent."""
    goals: List[Goal] = field(default_factory=list)
    tasks: List[Task] = field(default_factory=list)
    tools: List[Tool] = field(default_factory=list)
    research_history: List[ResearchResult] = field(default_factory=list)
    workspace_path: str = ""
    iteration: int = 0
    max_iterations: int = 50

    def save(self, path: Path) -> None:
        data = {
            "goals": [g.to_dict() for g in self.goals],
            "tasks": [t.to_dict() for t in self.tasks],
            "tools": [tool.to_dict() for tool in self.tools],
            "research_history": [r.to_dict() for r in self.research_history],
            "workspace_path": self.workspace_path,
            "iteration": self.iteration,
            "max_iterations": self.max_iterations,
        }
        path.write_text(json.dumps(data, indent=2))

    @classmethod
    def load(cls, path: Path) -> "AgentState":
        if not path.exists():
            return cls()
        data = json.loads(path.read_text())
        return cls(
            goals=[Goal.from_dict(g) for g in data.get("goals", [])],
            tasks=[Task.from_dict(t) for t in data.get("tasks", [])],
            tools=[Tool.from_dict(tool) for tool in data.get("tools", [])],
            research_history=[ResearchResult(**r) for r in data.get("research_history", [])],
            workspace_path=data.get("workspace_path", ""),
            iteration=data.get("iteration", 0),
            max_iterations=data.get("max_iterations", 50),
        )

    def get_task(self, task_id: str) -> Optional[Task]:
        for t in self.tasks:
            if t.id == task_id:
                return t
        return None

    def get_goal(self, goal_id: str) -> Optional[Goal]:
        for g in self.goals:
            if g.id == goal_id:
                return g
        return None

    def get_tool(self, tool_name: str) -> Optional[Tool]:
        for tool in self.tools:
            if tool.name == tool_name:
                return tool
        return None

    def add_tool(self, tool: Tool) -> None:
        existing = self.get_tool(tool.name)
        if existing:
            self.tools = [tool if t.name == tool.name else t for t in self.tools]
        else:
            self.tools.append(tool)

    def get_pending_tasks(self) -> List[Task]:
        return [t for t in self.tasks if t.status == TaskStatus.PENDING]

    def get_completed_tasks(self) -> List[Task]:
        return [t for t in self.tasks if t.status == TaskStatus.COMPLETED]

    def get_failed_tasks(self) -> List[Task]:
        return [t for t in self.tasks if t.status == TaskStatus.FAILED]

    def get_task_dependencies_met(self, task: Task) -> bool:
        for dep_id in task.depends_on:
            dep = self.get_task(dep_id)
            if dep is None or dep.status != TaskStatus.COMPLETED:
                return False
        return True
