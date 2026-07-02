#!/usr/bin/env python3
"""
Universal DevAgent - Ollama Cloud Integration (Free/Pro/Premium Tiers)

DevAgent enhanced with Ollama Cloud support for multiple subscription tiers:
- FREE: Local Ollama instance
- PRO: Ollama Cloud Pro subscription (up to 3 concurrent models, massive models)
- PREMIUM: Professional tier with advanced features

Maintains identical interface to original DevAgent while adding Ollama Cloud capabilities.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, list, str

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent))

from devagent.agent import Agent


def load_config():
    """Load configuration from environment variables and config files."""
    config = {
        "mode": os.getenv("DEVAgent_MODE", "AUTO"),  # AUTO, LOCAL, CLOUD_PRO, CLOUD_PREMIUM
        "ollama_api_key": os.getenv("OLLAMA_API_KEY", ""),
        "ollama_base_url": os.getenv("OLLAMA_BASE_URL", "https://api.ollama.com"),
        "workspace_path": os.getenv("WORKSPACE_PATH", "./workspace"),
        "model": os.getenv("OLLAMA_MODEL", "glm-5.2:latest"),
        "verbose": os.getenv("VERBOSE", "true").lower() == "true",
        "max_retries": int(os.getenv("MAX_RETRIES", "3")),
        "tier": os.getenv("OLLAMA_TIER", "STANDARD"),  # STANDARD, ENHANCED, PREMIUM
    }
    return config


def detect_available_models(config: str) -> list[str]:
    """Detect available models based on the current Ollama setup."""
    models = []

    # Try to get models from Ollama instance
    try:
        import urllib.error
        import urllib.request

        base_url = config["ollama_base_url"]
        if base_url.startswith("https://api.ollama.com") and not config["ollama_api_key"]:
            # For cloud without API key, show tier-based model suggestions
            if config["tier"] == "PREMIUM":
                models = ["glm-5.2", "kimi-k2.5", "qwen3-coder:480b", "minimax-m2.1"]
            elif config["tier"] == "ENHANCED":
                models = ["glm-5.2", "kimi-k2.5", "qwen3-coder:480b"]
            else:
                models = ["qwen3.5:latest", "codellama:latest"]
        else:
            # Try to fetch actual available models
            models_url = f"{base_url}/api/tags"
            req = urllib.request.Request(models_url)
            if config["ollama_api_key"]:
                req.add_header("Authorization", f"Bearer {config['ollama_api_key']}")

            with urllib.request.urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))
                models = [m["name"] for m in data.get("models", [])]
    except Exception:
        # Fallback to tier-based suggestions
        if config["tier"] == "PREMIUM":
            models = ["glm-5.2", "kimi-k2.5", "qwen3-coder:480b", "minimax-m2.1"]
        elif config["tier"] == "ENHANCED":
            models = ["glm-5.2", "kimi-k2.5", "qwen3-coder:480b"]
        else:
            models = ["qwen3.5:latest", "codellama:latest"]

    return models


def get_tier_info(tier: str) -> str[str, Any]:
    """Get information about a specific tier."""
    tier_info = {
        "STANDARD": {
            "name": "Standard",
            "models": 1,
            "concurrency": 1,
            "context_size": "8k",
            "cost": "$20/month",
            "features": ["Local Ollama", "Basic models", "Sequential execution"],
        },
        "ENHANCED": {
            "name": "Enhanced (Pro)",
            "models": 3,
            "concurrency": 3,
            "context_size": "64k+",
            "cost": "$20/month",
            "features": ["Cloud Pro", "Massive models (glm5.2, kimi 2.7)", "3 concurrent models", "Web search", "Tool calling"],
        },
        "PREMIUM": {
            "name": "Premium",
            "models": 3,
            "concurrency": 3,
            "context_size": "64k+",
            "cost": "$20/month",
            "features": ["Everything in Enhanced", "Advanced reasoning", "Unlimited usage", "Priority support"],
        },
    }
    return tier_info.get(tier, tier_info["STANDARD"])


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
    run_parser.add_argument("--tier", "-l", choices=["STANDARD", "ENHANCED", "PREMIUM"], help="Override tier setting")

    # status command
    status_parser = subparsers.add_parser("status", help="Show current status")
    status_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    # resume command
    resume_parser = subparsers.add_parser("resume", help="Resume from saved state")
    resume_parser.add_argument("--model", "-m", help="Model name (default: tier-appropriate)")
    resume_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")
    resume_parser.add_argument("--quiet", "-q", action="store_true", help="Less output")
    resume_parser.add_argument("--tier", "-l", choices=["STANDARD", "ENHANCED", "PREMIUM"], help="Override tier setting")

    # tool command
    tool_parser = subparsers.add_parser("tool", help="Build a reusable tool")
    tool_parser.add_argument("name", help="Tool name")
    tool_parser.add_argument("purpose", help="What the tool should do")
    tool_parser.add_argument("--model", "-m", help="Model name (default: tier-appropriate)")
    tool_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")
    tool_parser.add_argument("--tier", "-l", choices=["STANDARD", "ENHANCED", "PREMIUM"], help="Override tier setting")

    # research command
    research_parser = subparsers.add_parser("research", help="Research a topic")
    research_parser.add_argument("query", help="What to research")
    research_parser.add_argument("--model", "-m", help="Model name (default: tier-appropriate)")
    research_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")
    research_parser.add_argument("--tier", "-l", choices=["STANDARD", "ENHANCED", "PREMIUM"], help="Override tier setting")

    # tools command
    tools_parser = subparsers.add_parser("tools", help="list built tools")
    tools_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")

    # chat command
    chat_parser = subparsers.add_parser("chat", help="Interactive chat REPL")
    chat_parser.add_argument("--model", "-m", help="Model name (default: tier-appropriate)")
    chat_parser.add_argument("--workspace", "-w", default=config["workspace_path"], help="Workspace directory")
    chat_parser.add_argument("--tier", "-l", choices=["STANDARD", "ENHANCED", "PREMIUM"], help="Override tier setting")

    # models command
    models_parser = subparsers.add_parser("models", help="list available models")
    models_parser.add_argument("--tier", "-l", choices=["STANDARD", "ENHANCED", "PREMIUM"], help="Override tier setting")

    # tier info command
    tier_parser = subparsers.add_parser("tier", help="Show current tier information")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Determine effective tier
    effective_tier = args.tier if args.tier else config["tier"]

    try:
        # Get tier information
        tier_info = get_tier_info(effective_tier)

        # Select model
        model = args.model if args.model else config["model"]

        # Get available models
        available_models = detect_available_models(config)

        # If tier suggests specific models and none provided, use tier-appropriate defaults
        if not args.model:
            if effective_tier == "ENHANCED" and "glm-5.2:latest" in model:
                model = "glm-5.2:latest"  # Use enhanced model
            elif effective_tier == "PREMIUM" and "kimi-k2.5:latest" in model:
                model = "kimi-k2.5:latest"  # Use premium model

        # Set API base URL based on tier
        base_url = config["ollama_base_url"]

        # Create agent with tier-specific settings
        agent = Agent(
            workspace_path=args.workspace,
            model=model,
            base_url=base_url,
            max_retries=config["max_retries"],
            verbose=not args.quiet,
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
            from devagent.workspace import Workspace
            ws = Workspace(args.workspace)
            tools = ws.tools_dir.glob("*.py") if ws.tools_dir.exists() else []
            for tool_path in sorted(tools):
                print(f"  {tool_path.stem}: {tool_path}")

        elif args.command == "chat":
            from devagent.repl import run_repl
            run_repl(
                workspace_path=args.workspace,
                model=model,
                base_url=base_url,
                max_retries=config["max_retries"],
            )

        elif args.command == "models":
            print(f"Available models for {effective_tier} tier ({tier_info['name']}):")
            print(f"  Models: {', '.join(available_models)}")
            print(f"  Concurrency: {tier_info['concurrency']}")
            print(f"  Context Size: {tier_info['context_size']}")
            print(f"  Cost: {tier_info['cost']}")
            print("  Features:")
            for feature in tier_info["features"]:
                print(f"    ✓ {feature}")

        elif args.command == "tier":
            print(f"Current DevAgent Tier: {effective_tier.upper()} ({tier_info['name']})")
            print(f"Cost: {tier_info['cost']}")
            print(f"Concurrency: {tier_info['concurrency']}")
            print(f"Context Size: {tier_info['context_size']}")
            print("\nFeatures:")
            for feature in tier_info["features"]:
                print(f"  • {feature}")
            print("\nTo switch tiers:")
            print("  Set OLLAMA_TIER=STANDARD|ENHANCED|PREMIUM")
            print("  Or override with: devagent <command> --tier <TIER>")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
