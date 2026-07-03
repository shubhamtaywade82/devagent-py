"""Interactive REPL for the developer agent.

Chat-based terminal where you ask the agent to implement things one at a time.
The agent builds up a project incrementally across multiple turns.
"""

from __future__ import annotations

import sys
import time
from typing import Optional

from .agent import Agent
from .models import TaskStatus


HELP_TEXT = """
╔══════════════════════════════════════════════════════════════╗
║  DevAgent Chat - Interactive Development REPL               ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  Just describe what you want, one thing at a time.           ║
║  The agent will implement it, test it, and confirm.          ║
║                                                              ║
║  Commands:                                                   ║
║    /status   - Show project status                           ║
║    /files    - List project files                            ║
║    /tasks    - Show task history                             ║
║    /read <f> - Read a file                                   ║
║    /run <f>  - Run a Python file                             ║
║    /undo     - Undo last task                                ║
║    /help     - Show this help                                ║
║    /quit     - Exit                                          ║
║                                                              ║
║  Examples:                                                   ║
║    > Create a trading bot with Binance API                   ║
║    > Add a moving average crossover strategy                 ║
║    > Add position sizing with risk management                ║
║    > Add logging so I can see trades                         ║
║    > Run it in paper trading mode                            ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
"""


def run_repl(
    workspace_path: str = "./workspace",
    model: str = "qwen3.5:latest",
    base_url: str = "http://localhost:11434",
    max_retries: int = 3,
) -> None:
    """Run the interactive chat REPL."""
    agent = Agent(
        workspace_path=workspace_path,
        model=model,
        base_url=base_url,
        max_retries=max_retries,
        verbose=False,
    )

    print(HELP_TEXT)
    print(f"\033[36mWorkspace:\033[0m {workspace_path}")
    print(f"\033[36mModel:\033[0m {model}")
    print(f"\033[36mReady.\033[0m Type your request or /help for commands.\n")

    # Conversation history for context
    conversation: list[dict[str, str]] = []

    while True:
        try:
            user_input = input("\033[32m>\033[0m ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        # Handle slash commands
        if user_input.startswith("/"):
            cmd = user_input.split()[0].lower()
            args = user_input[len(cmd):].strip()

            if cmd == "/quit" or cmd == "/exit" or cmd == "/q":
                print("Goodbye!")
                break

            elif cmd == "/help":
                print(HELP_TEXT)
                continue

            elif cmd == "/status":
                agent.print_status()
                continue

            elif cmd == "/files":
                files = agent.workspace.list_files()
                if not files:
                    print("No files in workspace yet.")
                else:
                    print(f"\nFiles in {workspace_path}:")
                    for f in files:
                        if not f.startswith(".devagent"):
                            print(f"  {f}")
                print()
                continue

            elif cmd == "/tasks":
                if not agent.state.tasks:
                    print("No tasks yet.")
                else:
                    print("\nTask History:")
                    for t in agent.state.tasks:
                        icon = {"completed": "\033[32m✓\033[0m", "failed": "\033[31m✗\033[0m",
                                "in_progress": "\033[33m…\033[0m", "pending": "\033[90m·\033[0m"
                               }.get(t.status.value, "?")
                        print(f"  [{icon}] {t.title}")
                        if t.files_created:
                            print(f"      Files: {', '.join(t.files_created)}")
                print()
                continue

            elif cmd == "/read":
                if not args:
                    print("Usage: /read <filename>")
                    continue
                content = agent.workspace.read_file(args)
                if content is None:
                    print(f"File not found: {args}")
                else:
                    print(f"\n--- {args} ---")
                    print(content)
                    print("---\n")
                continue

            elif cmd == "/run":
                if not args:
                    print("Usage: /run <filename>")
                    continue
                result = agent.runner.run(f"python3 {args}", timeout=30)
                if result.stdout:
                    print(result.stdout)
                if result.stderr:
                    print(f"\033[31m{result.stderr}\033[0m")
                if not result.success:
                    print(f"(exit code {result.returncode})")
                continue

            elif cmd == "/undo":
                if agent.state.tasks:
                    last = agent.state.tasks[-1]
                    # Remove created files
                    for f in last.files_created:
                        p = agent.workspace.resolve_path(f)
                        if p.exists():
                            p.unlink()
                            print(f"  Removed: {f}")
                    agent.state.tasks.pop()
                    agent.save_state()
                    print("Undone.")
                else:
                    print("Nothing to undo.")
                continue

            else:
                print(f"Unknown command: {cmd}. Type /help for available commands.")
                continue

        # --- Normal request: hand off to agent ---
        conversation.append({"role": "user", "content": user_input})

        # Build context from conversation history
        context = ""
        if len(conversation) > 1:
            context = "Previous conversation:\n"
            for msg in conversation[-6:]:  # last 6 messages
                role = msg["role"]
                context += f"{role.upper()}: {msg['content']}\n"

        # Add existing project state
        existing_files = agent.workspace.read_workspace_files()
        if existing_files:
            context += "\nExisting files:\n"
            for path, content in existing_files.items():
                if not path.startswith(".devagent"):
                    context += f"  {path}\n"

        agent.verbose = True
        print(f"\n\033[35m[Thinking...]\033[0m")

        # Run the goal
        goal = agent.run_goal(user_input, goal_title=user_input[:60])
        agent.verbose = False

        # Summarize what was done
        completed = [t for t in agent.state.tasks if t.status == TaskStatus.COMPLETED]
        failed = [t for t in agent.state.tasks if t.status == TaskStatus.FAILED]

        if goal.completed:
            response = f"Done! Created/updated:"
            for t in completed[-5:]:  # last 5 tasks
                if t.files_created:
                    response += f"\n  ✓ {t.title} → {', '.join(t.files_created)}"
                else:
                    response += f"\n  ✓ {t.title}"
            if failed:
                response += f"\n\nFailed: {len(failed)} task(s)"
            print(f"\n\033[32m{response}\033[0m\n")
            conversation.append({"role": "assistant", "content": response})
        else:
            response = f"Partial progress."
            if completed:
                response += " Completed:"
                for t in completed[-3:]:
                    response += f"\n  ✓ {t.title}"
            if failed:
                response += "\n\nFailed:"
                for t in failed[-3:]:
                    err = t.result.error[:100] if t.result else "unknown"
                    response += f"\n  ✗ {t.title}: {err}"
            print(f"\n\033[33m{response}\033[0m\n")
            conversation.append({"role": "assistant", "content": response})

        # Reset iteration counter for next goal
        agent.state.iteration = 0
        agent.save_state()
