#!/usr/bin/env python3
"""
Unified Ollama Cloud Pro DevAgent CLI - Clone of Claude/Codex/Cursor agents

This agent leverages the Ollama Cloud Pro subscription APIs to access
massive models like glm5.2, kimi 2.7, gemma4, and others with support
for concurrent execution, web search, tool calling, and advanced
reasoning capabilities.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent))

from devagent_code.agent import Agent
from devagent_code.llm import LLMClient


def load_config():
    """Load configuration from environment variables and config files."""
    config = {
        "ollama_api_key": os.getenv("OLLAMA_API_KEY", ""),
        "ollama_base_url": os.getenv("OLLAMA_BASE_URL", "https://api.ollama.com"),
        "workspace_path": os.getenv("WORKSPACE_PATH", "./workspace"),
        "model": os.getenv("OLLAMA_MODEL", "glm-5.2:latest"),
        "verbose": os.getenv("VERBOSE", "true").lower() == "true",
        "max_retries": int(os.getenv("MAX_RETRIES", "3")),
    }
    return config


def create_ollama_pro_llm_client(config: Dict) -> LLMClient:
    """Create an LLM client configured for Ollama Cloud Pro APIs."""
    return LLMClient(
        model=config["model"],
        base_url=config["ollama_base_url"],
        temperature=0.3,
        max_tokens=8192,
    )


def main():
    config = load_config()

    parser = argparse.ArgumentParser(
        prog="ollama-agent",
        description="DevAgent enhanced for Ollama Cloud Pro subscription",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # run command
    run_parser = subparsers.add_parser("run", help="Run a goal with Ollama Cloud Pro")
    run_parser.add_argument("goal", help="Description of what to build")
    run_parser.add_argument("--title", "-t", help="Short title for the goal")
    run_parser.add_argument("--model", "-m", default=config["model"], help="Ollama Cloud Pro model name")
    run_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")
    run_parser.add_argument("--max-retries", "-r", type=int, default=config["max_retries"], help="Max retries per task")
    run_parser.add_argument("--quiet", "-q", action="store_true", help="Less output")

    # status command
    status_parser = subparsers.add_parser("status", help="Show current status")
    status_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    # resume command
    resume_parser = subparsers.add_parser("resume", help="Resume from saved state")
    resume_parser.add_argument("--model", "-m", default=config["model"], help="Ollama Cloud Pro model name")
    resume_parser.add_argument("--base-url", "-u", default="https://api.ollama.com", help="Ollama Cloud Pro API URL")
    resume_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")
    resume_parser.add_argument("--quiet", "-q", action="store_true", help="Less output")

    # tool command
    tool_parser = subparsers.add_parser("tool", help="Build a reusable tool with Ollama Pro")
    tool_parser.add_argument("name", help="Tool name")
    tool_parser.add_argument("purpose", help="What the tool should do")
    tool_parser.add_argument("--model", "-m", default=config["model"], help="Ollama Cloud Pro model name")
    tool_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    # research command
    research_parser = subparsers.add_parser("research", help="Research a topic with Ollama Pro")
    research_parser.add_argument("query", help="What to research")
    research_parser.add_argument("--model", "-m", default=config["model"], help="Ollama Cloud Pro model name")
    research_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    # tools command
    tools_parser = subparsers.add_parser("tools", help="List built tools")
    tools_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    # chat command
    chat_parser = subparsers.add_parser("chat", help="Interactive chat REPL with Ollama Pro")
    chat_parser.add_argument("--model", "-m", default=config["model"], help="Ollama Cloud Pro model name")
    chat_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    # Available models subcommand
    models_parser = subparsers.add_parser("models", help="List available Ollama Cloud Pro models")
    models_parser.add_argument("--base-url", "-u", default="https://api.ollama.com", help="Ollama Cloud Pro API URL")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        if args.command == "run":
            agent = Agent(
                workspace_path=args.workspace,
                model=args.model,
                base_url="https://api.ollama.com",
                max_retries=config["max_retries"],
                verbose=not args.quiet,
            )
            goal_obj = agent.run_goal(args.goal, goal_title=args.title)
            agent.print_status()
            sys.exit(0 if goal_obj.completed else 1)

        elif args.command == "status":
            agent = Agent(
                workspace_path=args.workspace,
                verbose=not args.quiet,
            )
            agent.print_status()

        elif args.command == "resume":
            agent = Agent(
                workspace_path=args.workspace,
                model=args.model,
                base_url="https://api.ollama.com",
                verbose=not args.quiet,
            )
            agent.log("Resuming from saved state...", "STEP")
            agent.execute_pending_tasks()
            agent.print_status()

        elif args.command == "tool":
            agent = Agent(
                workspace_path=args.workspace,
                model=args.model,
                verbose=True,
            )
            tool = agent.build_tool(args.name, args.purpose)
            print(f"Tool built: {tool.path}")
            if tool.metadata.get("verification_failed"):
                print("WARNING: Tool verification failed")
                sys.exit(1)

        elif args.command == "research":
            agent = Agent(
                workspace_path=args.workspace,
                model=args.model,
                verbose=True,
            )
            result = agent.research(args.query)
            print(f"\nSummary: {result.summary}")
            print("\nFindings:")
            for f in result.findings:
                print(f"  - {f}")

        elif args.command == "tools":
            from devagent_code.workspace import Workspace
            ws = Workspace(args.workspace)
            tools = ws.tools_dir.glob("*.py") if ws.tools_dir.exists() else []
            for tool_path in sorted(tools):
                print(f"  {tool_path.stem}: {tool_path}")

        elif args.command == "chat":
            from devagent_code.repl import run_repl
            run_repl(
                workspace_path=args.workspace,
                model=args.model,
                base_url="https://api.ollama.com",
                max_retries=config["max_retries"],
            )

        elif args.command == "models":
            import urllib.request
            import urllib.error

            models_url = f"{args.base_url}/api/tags"
            try:
                req = urllib.request.Request(models_url)
                if config["ollama_api_key"]:
                    req.add_header("Authorization", f"Bearer {config['ollama_api_key']}")

                with urllib.request.urlopen(req, timeout=30) as response:
                    data = json.loads(response.read().decode("utf-8"))
                    models = data.get("models", [])
                    print(f"Available Ollama Cloud Pro Models:")
                    print(f"Model Name\t\tDescription")
                    print(f"{'='*50}")
                    for model in sorted(models, key=lambda x: x.get("name", "")):
                        name = model.get("name", "unknown")
                        size = model.get("size", 0)
                        if size > 0:
                            size_gb = size / (1024**3)
                            print(f"{name:<30}\t\t{size_gb:.2f}GB")
                        else:
                            print(f"{name:<30}")
            except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError) as e:
                print(f"Error fetching models: {e}")
                sys.exit(1)

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
