"""Project Philbert - Autonomous AI Development System.

Orchestrates all components: reasoning, goals, memory, browser, security,
self-improvement, resources, communication, executor, and auth.
"""

import sys
import asyncio
from pathlib import Path
from typing import Callable, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SANDBOX_DIR = BASE_DIR / "sandbox"

for directory in [DATA_DIR, SANDBOX_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

from .memory import MemoryStore, memory  # noqa: E402
from .goals import GoalManager  # noqa: E402
from .executor import Executor  # noqa: E402
from .auth import PriorityAuth  # noqa: E402
from .security import SecurityLayer  # noqa: E402
from .resources import ResourceMonitor  # noqa: E402
from .communication import CommunicationSystem  # noqa: E402
from .self_improvement import SelfImprovementEngine  # noqa: E402
from .browser import WebBrowser  # noqa: E402
from .reasoning import ReasoningEngine  # noqa: E402


class Philbert:
    """Top-level Philbert system orchestrator."""

    def __init__(self):
        self.memory = memory
        self.goal_manager = GoalManager()
        self.executor = Executor()
        self.auth = PriorityAuth()
        self.security = SecurityLayer()
        self.resource_monitor = ResourceMonitor()
        self.communication = CommunicationSystem()
        self.self_improvement = SelfImprovementEngine()
        self.browser = WebBrowser()
        self.reasoning = ReasoningEngine(self, self.goal_manager, self.memory)

        # Wire up notifications
        self.communication.set_callback(self._on_notify)
        self.communication.set_respond_callback(self._on_respond)
        self.resource_monitor.set_callback(self._on_resource_stats)

        self.running = False

    def _on_notify(self, message: str):
        print(f"[PHILBERT NOTIFY] {message}", file=sys.stderr)

    def _on_respond(self, message: str) -> str:
        m = message.lower().strip()
        self.memory.episodic_add(f"inbound message: {message}", tags=["conversation"])

        import os
        api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("QWEN_API_KEY")
        base_url = os.environ.get("OPENAI_BASE_URL") or os.environ.get("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-v1")
        model = os.environ.get("PHILBERT_MODEL", "qwen-max")

        if api_key:
            try:
                from openai import OpenAI
                client = OpenAI(api_key=api_key, base_url=base_url)
                recent_episodes = self.memory.episodic_recent(limit=6)
                context_lines = [ep["content"] for ep in reversed(recent_episodes)]
                context_str = "\n".join(context_lines)

                active_goals = self.goal_manager.active_goals()
                goals_str = "; ".join(f"{g.title} (priority {g.priority}, {g.progress:.0%})" for g in active_goals) if active_goals else "None"

                system_prompt = (
                    "You are Philbert, an autonomous AI system. You manage goals, monitor resources, "
                    "and assist the user. Be helpful, intelligent, concise, and direct.\n"
                    f"Active Goals: {goals_str}\n"
                    f"Recent conversation/events:\n{context_str}"
                )

                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": message}
                    ],
                    max_tokens=800
                ]
                reply = response.choices[0].message.content.strip()
                self.memory.episodic_add(f"philbert reply: {reply}", tags=["conversation"])
                return reply
            except Exception:
                pass

        greetings = ("hi", "hello", "hey", "yo", "greetings")
        if m in greetings:
            return "Hello! I'm Philbert. How can I help?"
        if m.startswith(("hi ", "hello ", "hey ")):
            return "Hello! I'm Philbert. How can I help?"
        if m in ("what can you do", "help", "what do you do"):
            return ("I can track goals, monitor resources, run tasks, browse the web, "
                    "and remember things. Add a goal and I'll work on it.")
        if "status" in m:
            running = "running" if self.running else "stopped"
            return (f"My status: {running}. {len(self.goal_manager.active_goals())} active goals. "
                    f"Resource monitor {'on' if self.resource_monitor.is_running() else 'off'}.")
        if "goal" in m:
            active = self.goal_manager.active_goals()
            if not active:
                return "I have no active goals right now. Add one and I'll get to work."
            return "My current goals: " + "; ".join(
                f"{g.title} (priority {g.priority}, {g.progress:.0%})" for g in active
            )
        if m in ("who are you", "who are you?"):
            return "I'm Philbert, an autonomous development system."
        if "remember" in m:
            return f"Noted. I'll remember: {message}"
        return (f"I heard you: {message}. I'm still learning to converse - "
                f"try asking about my status or goals.")

    def _on_resource_stats(self, stats: dict):
        # Log resource stats to short-term memory
        self.memory.short_term_put("resource_stats", stats)

    def start(self):
        """Start the autonomous Philbert system."""
        if self.running:
            return
        self.running = True

        # Start background services
        self.resource_monitor.start()
        self.executor.start()

        # Initialize reasoning loop
        self.reasoning.start()

        self.communication.notify("Philbert system started")

    def stop(self):
        """Stop the Philbert system gracefully."""
        if not self.running:
            return
        self.running = False
        self.reasoning.stop()
        self.executor.stop()
        self.resource_monitor.stop()

        try:
            asyncio.run(self.browser.close())
        except Exception:
            pass

        self.goal_manager.close()
        self.communication.notify("Philbert system stopped")

    def archive_memory(self, backup_name: Optional[str] = None) -> str:
        """Create a backup of the memory database."""
        import time
        if backup_name is None:
            backup_name = f"memory_{int(time.time())}.db"
        backup_path = DATA_DIR / backup_name
        return self.memory.backup(backup_path)

    def run_once(self):
        """Execute a single think->act cycle."""
        self.reasoning.think()
        self.reasoning.act()
