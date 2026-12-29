"""Command-line interface for Project Philbert.

Provides a way to communicate with Philbert via command-line commands.
Parses user input and translates it into actions on the Philbert system:
lifecycle (start/stop/run/chat), status, sending messages, and adding goals.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable, List

# Add the Philbert package directory so relative imports resolve when run as
# a standalone script or via ``python -m philbert``.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from .philbert import Philbert  # noqa: E402
from .ui import PhilbertUI  # noqa: E402


class PhilbertCLI:
    """Thin CLI wrapper around the Philbert orchestrator."""

    def __init__(self) -> None:
        self.philbert: Philbert | None = None
        self.commands: dict[str, Callable[[argparse.Namespace], None]] = {
            "start": self.cmd_start,
            "stop": self.cmd_stop,
            "run": self.cmd_run,
            "chat": self.cmd_chat,
            "status": self.cmd_status,
            "send": self.cmd_send,
            "goal": self.cmd_goal,
            "help": self.cmd_help,
            "ui": self.cmd_ui,
        }

    # -- load ---------------------------------------------------------------
    def _ensure(self) -> Philbert:
        if self.philbert is None:
            self.philbert = Philbert()
        return self.philbert

    # -- lifecycle ----------------------------------------------------------
    def cmd_start(self, args: argparse.Namespace) -> None:
        """Start the Philbert system."""
        p = self._ensure()
        if p.running:
            print("Philbert system is already running.")
            return
        p.start()
        print("Philbert system started.")

    def cmd_stop(self, args: argparse.Namespace) -> None:
        """Stop the Philbert system."""
        p = self._ensure()
        if not p.running:
            print("Philbert system is not running.")
            return
        p.stop()
        print("Philbert system stopped.")

    def cmd_run(self, args: argparse.Namespace) -> None:
        """Execute a single think-act cycle."""
        p = self._ensure()
        p.run_once()
        print("Philbert executed one think-act cycle.")

    def cmd_chat(self, args: argparse.Namespace) -> None:
        """Enter interactive chat mode with Philbert."""
        p = self._ensure()
        if not p.running:
            p.start()

        print("Philbert chat mode active. Commands: goal <title> [--priority N], send <message>, status, quit")

        try:
            while True:
                try:
                    line = input("> ").strip()
                    if not line:
                        continue

                    parts = line.split()
                    cmd = parts[0]

                    if cmd in ("quit", "exit"):
                        p.stop()
                        print("Philbert system stopped.")
                        break

                    elif cmd == "goal":
                        if len(parts) < 2:
                            print("Usage: goal <title> [--priority N]")
                            continue
                        title = " ".join(parts[1:])
                        priority = 0.5
                        if "--priority" in parts:
                            idx = parts.index("--priority")
                            if idx + 1 < len(parts):
                                try:
                                    priority = float(parts[idx + 1])
                                except ValueError:
                                    print("--priority expects a number")
                                    continue
                        p.goal_manager.add_goal(title, priority=priority)
                        print(f"Added goal: {title} (Priority: {priority})")

                    elif cmd == "send":
                        if len(parts) < 2:
                            print("Usage: send <message>")
                            continue
                        message = " ".join(parts[1:])
                        p.communication.notify(f"You: {message}")
                        response = p.communication.respond(message)
                        print(f"Message sent: {message}")
                        print(f"Philbert responded: {response}")

                    elif cmd == "status":
                        print(f"running: {p.running}")
                        print(f"resource_monitor: {p.resource_monitor.is_running()}")
                        print(f"executor: {p.executor.is_running()}")
                        print(f"reasoning: {p.reasoning.is_running()}")
                        print(f"recent_notifications: {len(p.communication.recent())}")

                    else:
                        print(f"Unknown command: {cmd}. Available: goal, send, status, quit.")

                except (EOFError, KeyboardInterrupt):
                    print("\nExiting chat mode.")
                    p.stop()
                    break

        except Exception as e:
            print(f"Error in chat mode: {e}")
            p.stop()

    def cmd_ui(self, args: argparse.Namespace) -> None:
        """Launch the web-based UI for Philbert."""
        ui = PhilbertUI()
        print(f"Philbert UI running at {ui.url}")
        ui.run_forever()

    # -- informational ------------------------------------------------------
    def cmd_status(self, args: argparse.Namespace) -> None:
        """Show the current status of Philbert components."""
        p = self._ensure()
        print(f"running: {p.running}")
        print(f"resource_monitor: {p.resource_monitor.is_running()}")
        print(f"executor: {p.executor.is_running()}")
        print(f"reasoning: {p.reasoning.is_running()}")
        print(f"recent_notifications: {len(p.communication.recent())}")

    # -- messaging ----------------------------------------------------------
    def cmd_send(self, args: argparse.Namespace) -> None:
        """Send a message to Philbert."""
        p = self._ensure()
        message = " ".join(args.message) if args.message else "test message"
        p.communication.notify(f"You: {message}")
        response = p.communication.respond(message)
        print(f"Message sent: {message}")
        print(f"Philbert responded: {response}")

    def cmd_goal(self, args: argparse.Namespace) -> None:
        """Add a goal to the Philbert system."""
        p = self._ensure()
        goal = p.goal_manager.add_goal(args.title, priority=args.priority)
        print(f"Added goal: {goal.title} (ID: {goal.id}, Priority: {goal.priority})")

    def cmd_help(self, args: argparse.Namespace) -> None:
        """Show help information."""
        print("Philbert CLI - Command Line Interface for Project Philbert")
        print("Available commands:")
        for cmd, handler in self.commands.items():
            if cmd != "help":
                doc = handler.__doc__.split("\n")[0] if handler.__doc__ else ""
                print(f"  {cmd} - {doc}")
        print("\nExamples:")
        print("  philbert start")
        print("  philbert stop")
        print("  philbert run")
        print("  philbert status")
        print("  philbert send \"Hello Philbert\"")
        print("  philbert goal \"Monitor system\" --priority 5")
        print("  philbert chat")

    # -- entry point --------------------------------------------------------
    def parse_args(self, argv: List[str]) -> None:
        if argv and argv[0] in ("-h", "--help", "help"):
            self.cmd_help(argparse.Namespace())
            return

        parser = argparse.ArgumentParser(
            description="Philbert CLI - Command Line Interface for Project Philbert",
            add_help=False,
        )
        subparsers = parser.add_subparsers(dest="command", help="Available commands")

        subparsers.add_parser("start", help="Start the Philbert system")
        subparsers.add_parser("stop", help="Stop the Philbert system")
        subparsers.add_parser("run", help="Execute a single think-act cycle")
        subparsers.add_parser("chat", help="Enter interactive chat mode")
        subparsers.add_parser("status", help="Show current status")
        subparsers.add_parser("help", help="Show help information")

        send_parser = subparsers.add_parser("send", help="Send a message to Philbert")
        send_parser.add_argument("message", nargs="+", help="Message to send")

        goal_parser = subparsers.add_parser("goal", help="Add a goal")
        goal_parser.add_argument("title", help="Goal title")
        goal_parser.add_argument("--priority", type=float, default=0.5, help="Goal priority (default: 0.5)")

        subparsers.add_parser("ui", help="Launch the web-based UI for Philbert")

        args = parser.parse_args(argv)

        if args.command:
            handler = self.commands.get(args.command)
            if handler:
                handler(args)
            else:
                self.cmd_help(args)
        else:
            self.cmd_help(args)


def main(argv: List[str] | None = None) -> None:
    """Main entry point for the CLI."""
    cli = PhilbertCLI()
    try:
        cli.parse_args(sys.argv[1:] if argv is None else argv)
    except KeyboardInterrupt:
        print("\nInterrupted. Exiting.")
        sys.exit(0)


if __name__ == "__main__":
    main()
