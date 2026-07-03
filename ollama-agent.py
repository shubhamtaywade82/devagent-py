#!/usr/bin/env python3
"""
Universal DevAgent - Ollama Cloud Integration (Free/Pro/Premium Tiers)

DevAgent enhanced with Ollama Cloud support for multiple subscription tiers:
- FREE: Local Ollama instance
- PRO: Ollama Cloud Pro subscription (up to 3 concurrent models, massive models)
- PREMIUM: Professional tier with advanced features

Maintains identical interface to original DevAgent while adding Ollama Cloud capabilities and Full REPL support.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent))

from devagent_code.agent import Agent
from devagent_code.llm import LLMClient
from devagent_code.repl import run_repl


def load_config():
    """Load configuration from environment variables and config files."""

    # Try to load .env file
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ[key.strip()] = value.strip()

    config = {
        "mode": os.getenv("DEVAgent_MODE", "AUTO"),  # AUTO, LOCAL, CLOUD_PRO, CLOUD_PREMIUM
        "ollama_api_key": os.getenv("OLLAMA_API_KEY", ""),
        "ollama_base_url": os.getenv("OLLAMA_BASE_URL", "https://api.ollama.com"),
        "workspace_path": os.getenv("WORKSPACE_PATH", "./workspace"),
        "model": os.getenv("OLLAMA_MODEL", "qwen3.5:latest"),
        "verbose": os.getenv("VERBOSE", "true").lower() == "true",
        "max_retries": int(os.getenv("MAX_RETRIES", "3")),
        "tier": os.getenv("OLLAMA_TIER", "STANDARD"),  # STANDARD, ENHANCED, PREMIUM
    }
    return config


def main():
    config = load_config()

    parser = argparse.ArgumentParser(
        prog="devagent",
        description="Universal DevAgent with Ollama Cloud support (Free/Pro/Premium tiers)",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # run command
    run_parser = subparsers.add_parser("run", help="Run a goal")
    run_parser.add_argument("goal", help="Description of what to build")
    run_parser.add_argument("--title", "-t", help="Short title for the goal")
    run_parser.add_argument("--model", "-m", help="Model name (default: tier-appropriate)")
    run_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")
    run_parser.add_argument("--max-retries", "-r", type=int, default=config["max_retries"], help="Max retries per task")
    run_parser.add_argument("--quiet", "-q", action="store_true", help="Less output")

    # status command
    status_parser = subparsers.add_parser("status", help="Show current status")
    status_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    # resume command
    resume_parser = subparsers.add_parser("resume", help="Resume from saved state")
    resume_parser.add_argument("--model", "-m", help="Model name (default: tier-appropriate)")
    resume_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")
    resume_parser.add_argument("--quiet", "-q", action="store_true", help="Less output")

    # tool command
    tool_parser = subparsers.add_parser("tool", help="Build a reusable tool")
    tool_parser.add_argument("name", help="Tool name")
    tool_parser.add_argument("purpose", help="What the tool should do")
    tool_parser.add_argument("--model", "-m", help="Model name (default: tier-appropriate)")
    tool_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    # research command
    research_parser = subparsers.add_parser("research", help="Research a topic")
    research_parser.add_argument("query", help="What to research")
    research_parser.add_argument("--model", "-m", help="Model name (default: tier-appropriate)")
    research_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    # tools command
    tools_parser = subparsers.add_parser("tools", help="List built tools")
    tools_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    # chat command
    chat_parser = subparsers.add_parser("chat", help="Interactive chat REPL")
    chat_parser.add_argument("--model", "-m", help="Model name (default: tier-appropriate)")
    chat_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        # Determine effective configuration
        model = args.model if args.model else config["model"]
        base_url = config["ollama_base_url"]
        workspace = args.workspace
        api_key = config["ollama_api_key"]

        # Create agent with Ollama Cloud configuration
        agent = Agent(
            workspace_path=workspace,
            model=model,
            base_url=base_url,
            max_retries=config["max_retries"],
            verbose=True,
        )

        if args.command == "run":
            goal_obj = agent.run_goal(args.goal, goal_title=args.title)
            agent.print_status()
            sys.exit(0 if goal_obj.completed else 1)

        elif args.command == "status":
            agent.print_status()

        elif args.command == "resume":
            agent.log("Resuming from saved state...", "STEP")
            agent.execute_pending_tasks()
            agent.print_status()

        elif args.command == "tool":
            tool = agent.build_tool(args.name, args.purpose)
            print(f"Tool built: {tool.path}")
            if tool.metadata.get("verification_failed"):
                print("WARNING: Tool verification failed")
                sys.exit(1)

        elif args.command == "research":
            result = agent.research(args.query)
            print(f"\nSummary: {result.summary}")
            print("\nFindings:")
            for f in result.findings:
                print(f"  - {f}")

        elif args.command == "tools":
            from devagent_code.workspace import Workspace
            ws = Workspace(workspace)
            tools = ws.tools_dir.glob("*.py") if ws.tools_dir.exists() else []
            for tool_path in sorted(tools):
                print(f"  {tool_path.stem}: {tool_path}")

        elif args.command == "chat":
                run_repl(
                    workspace_path=workspace,
                    model=model,
                    base_url=base_url,
                    max_retries=config["max_retries"],
                )

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
