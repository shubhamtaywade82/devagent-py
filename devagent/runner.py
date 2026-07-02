"""Subprocess execution engine for the developer agent."""

from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class RunResult:
    """Result of a subprocess execution."""
    command: str
    returncode: int
    stdout: str
    stderr: str
    duration: float
    timed_out: bool = False

    @property
    def success(self) -> bool:
        return self.returncode == 0 and not self.timed_out

    def to_dict(self) -> Dict:
        return {
            "command": self.command,
            "returncode": self.returncode,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "duration": self.duration,
            "timed_out": self.timed_out,
        }


class Runner:
    """Executes shell commands and Python scripts with timeout and capture."""

    def __init__(self, cwd: str = ".", env: Optional[Dict[str, str]] = None, timeout: int = 120):
        self.cwd = cwd
        self.env = {**os.environ, **(env or {})}
        self.timeout = timeout

    def run(self, command: str, cwd: Optional[str] = None, timeout: Optional[int] = None, env: Optional[Dict[str, str]] = None) -> RunResult:
        """Run a shell command and return the result."""
        effective_cwd = cwd or self.cwd
        effective_timeout = timeout or self.timeout
        effective_env = {**self.env, **(env or {})}

        start = time.time()
        timed_out = False
        try:
            proc = subprocess.run(
                command,
                shell=True,
                cwd=effective_cwd,
                env=effective_env,
                capture_output=True,
                timeout=effective_timeout,
            )
            return RunResult(
                command=command,
                returncode=proc.returncode,
                stdout=proc.stdout.decode(errors="replace"),
                stderr=proc.stderr.decode(errors="replace"),
                duration=time.time() - start,
            )
        except subprocess.TimeoutExpired:
            timed_out = True
            return RunResult(
                command=command,
                returncode=-1,
                stdout="",
                stderr=f"Command timed out after {effective_timeout}s",
                duration=time.time() - start,
                timed_out=True,
            )
        except Exception as e:
            return RunResult(
                command=command,
                returncode=-1,
                stdout="",
                stderr=str(e),
                duration=time.time() - start,
            )

    def run_python(self, code: str, cwd: Optional[str] = None, timeout: Optional[int] = None) -> RunResult:
        """Run Python code directly via -c flag."""
        import shlex
        return self.run(f"python3 -c {shlex.quote(code)}", cwd=cwd, timeout=timeout)

    def run_script(self, script_path: str, args: str = "", cwd: Optional[str] = None, timeout: Optional[int] = None) -> RunResult:
        """Run a Python script file."""
        return self.run(f"python3 {script_path} {args}", cwd=cwd, timeout=timeout)

    def check_file_syntax(self, file_path: str) -> RunResult:
        """Check Python file syntax without executing."""
        return self.run(f"python3 -m py_compile {file_path}")

    def install_package(self, package: str) -> RunResult:
        """Install a Python package via pip."""
        return self.run(f"pip3 install {package}")

    def check_command_exists(self, command: str) -> bool:
        """Check if a shell command exists."""
        result = self.run(f"which {command}", timeout=5)
        return result.success
