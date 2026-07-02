"""CLI entry point for the developer agent."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="devagent",
        description="Self-improving developer agent that researches, builds tools, and implements goals.",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # run command
    run_parser = subparsers.add_parser("run", help="Run a goal")
    run_parser.add_argument("goal", help="Description of what to build")
    run_parser.add_argument("--title", "-t", help="Short title for the goal")
    run_parser.add_argument("--model", "-m", default="qwen3.5:latest", help="LLM model name")
    run_parser.add_argument("--base-url", "-u", default="http://localhost:11434", help="Ollama API URL")
    run_parser.add_argument("--workspace", "-w", default="./workspace", help="Workspace directory")
    run_parser.add_argument("--max-retries", "-r", type=int, default=3, help="Max retries per task")
    run_parser.add_argument("--quiet", "-q", action="store_true", help="Less output")

    # status command
    status_parser = subparsers.add_parser("status", help="Show current status")
    status_parser.add_argument("--workspace", "-w", default="./workspace", help="Workspace directory")

    # resume command
    resume_parser = subparsers.add_parser("resume", help="Resume from saved state")
    resume_parser.add_argument("--model", "-m", default="qwen3.5:latest", help="LLM model name")
    resume_parser.add_argument("--base-url", "-u", default="http://localhost:11434", help="Ollama API URL")
    resume_parser.add_argument("--workspace", "-w", default="./workspace", help="Workspace directory")
    resume_parser.add_argument("--quiet", "-q", action="store_true", help="Less output")

    # tool command
    tool_parser = subparsers.add_parser("tool", help="Build a reusable tool")
    tool_parser.add_argument("name", help="Tool name")
    tool_parser.add_argument("purpose", help="What the tool should do")
    tool_parser.add_argument("--model", "-m", default="qwen3.5:latest", help="LLM model name")
    tool_parser.add_argument("--base-url", "-u", default="http://localhost:11434", help="Ollama API URL")
    tool_parser.add_argument("--workspace", "-w", default="./workspace", help="Workspace directory")

    # research command
    research_parser = subparsers.add_parser("research", help="Research a topic")
    research_parser.add_argument("query", help="What to research")
    research_parser.add_argument("--model", "-m", default="qwen3.5:latest", help="LLM model name")
    research_parser.add_argument("--base-url", "-u", default="http://localhost:11434", help="Ollama API URL")
    research_parser.add_argument("--workspace", "-w", default="./workspace", help="Workspace directory")

    # tools command
    tools_parser = subparsers.add_parser("tools", help="List built tools")
    tools_parser.add_argument("--workspace", "-w", default="./workspace", help="Workspace directory")

    # chat command
    chat_parser = subparsers.add_parser("chat", help="Interactive chat REPL")
    chat_parser.add_argument("--model", "-m", default="qwen3.5:latest", help="LLM model name")
    chat_parser.add_argument("--base-url", "-u", default="http://localhost:11434", help="Ollama API URL")
    chat_parser.add_argument("--workspace", "-w", default="./workspace", help="Workspace directory")
    chat_parser.add_argument("--max-retries", "-r", type=int, default=3, help="Max retries per task")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Import here to avoid slow startup for --help
    from .agent import Agent

    if args.command == "run":
        agent = Agent(
            workspace_path=args.workspace,
            model=args.model,
            base_url=args.base_url,
            max_retries=args.max_retries,
            verbose=not args.quiet,
        )
        goal = agent.run_goal(args.goal, goal_title=args.title)
        agent.print_status()
        sys.exit(0 if goal.completed else 1)

    elif args.command == "status":
        agent = Agent(
            workspace_path=args.workspace,
            verbose=False,
        )
        agent.print_status()

    elif args.command == "resume":
        agent = Agent(
            workspace_path=args.workspace,
            model=args.model,
            base_url=args.base_url,
            verbose=not args.quiet,
        )
        agent.log("Resuming from saved state...", "STEP")
        agent.execute_pending_tasks()
        agent.print_status()

    elif args.command == "tool":
        agent = Agent(
            workspace_path=args.workspace,
            model=args.model,
            base_url=args.base_url,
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
            base_url=args.base_url,
        )
        result = agent.research(args.query)
        print(f"\nSummary: {result.summary}")
        print("\nFindings:")
        for f in result.findings:
            print(f"  - {f}")

    elif args.command == "tools":
        from .workspace import Workspace
        ws = Workspace(args.workspace)
        tools = ws.tools_dir.glob("*.py") if ws.tools_dir.exists() else []
        for tool_path in sorted(tools):
            print(f"  {tool_path.stem}: {tool_path}")

    elif args.command == "chat":
        from .repl import run_repl
        run_repl(
            workspace_path=args.workspace,
            model=args.model,
            base_url=args.base_url,
            max_retries=args.max_retries,
        )


if __name__ == "__main__":
    main()
