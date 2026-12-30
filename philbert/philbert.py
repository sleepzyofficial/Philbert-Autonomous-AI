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

        # Register executor handlers for LLM-driven actions
        self._register_executor_handlers()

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
                )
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

    def _register_executor_handlers(self):
        """Register handlers that the LLM can invoke via the executor."""
        self.executor.register_handler("browser_goto", self._handler_browser_goto)
        self.executor.register_handler("browser_title", self._handler_browser_title)
        self.executor.register_handler("goal_update", self._handler_goal_update)
        self.executor.register_handler("goal_complete", self._handler_goal_complete)
        self.executor.register_handler("goal_add", self._handler_goal_add)
        self.executor.register_handler("memory_put", self._handler_memory_put)
        self.executor.register_handler("memory_get", self._handler_memory_get)
        self.executor.register_handler("memory_episodic_add", self._handler_memory_episodic_add)
        self.executor.register_handler("self_improvement_propose", self._handler_self_improvement_propose)
        self.executor.register_handler("self_improvement_test", self._handler_self_improvement_test)
        self.executor.register_handler("self_improvement_apply", self._handler_self_improvement_apply)
        self.executor.register_handler("system_status", self._handler_system_status)

    # -- executor handlers --------------------------------------------------
    def _handler_browser_goto(self, payload: dict) -> dict:
        url = payload.get("url")
        if not url:
            return {"error": "url required"}
        if not self.browser.is_available():
            self.browser.start()
        content = self.browser.goto(url)
        return {"url": url, "content_length": len(content) if content else 0, "success": content is not None}

    def _handler_browser_title(self, payload: dict) -> dict:
        if not self.browser.is_available():
            self.browser.start()
        title = self.browser.get_title()
        return {"title": title}

    def _handler_goal_update(self, payload: dict) -> dict:
        goal_id = payload.get("goal_id")
        progress = payload.get("progress", 0.0)
        note = payload.get("note")
        if not goal_id:
            return {"error": "goal_id required"}
        ok = self.goal_manager.update_progress(goal_id, progress, note)
        return {"success": ok}

    def _handler_goal_complete(self, payload: dict) -> dict:
        goal_id = payload.get("goal_id")
        if not goal_id:
            return {"error": "goal_id required"}
        ok = self.goal_manager.complete_goal(goal_id)
        return {"success": ok}

    def _handler_goal_add(self, payload: dict) -> dict:
        title = payload.get("title")
        priority = payload.get("priority", 0.5)
        if not title:
            return {"error": "title required"}
        goal = self.goal_manager.add_goal(title, priority)
        return {"goal_id": goal.id, "title": goal.title}

    def _handler_memory_put(self, payload: dict) -> dict:
        key = payload.get("key")
        value = payload.get("value")
        layer = payload.get("layer", "short_term")
        if key is None:
            return {"error": "key required"}
        if layer == "short_term":
            self.memory.short_term_put(key, value)
        elif layer == "long_term":
            self.memory.long_term_put(key, value)
        elif layer == "project":
            self.memory.project_put(key, value)
        else:
            return {"error": f"unknown layer: {layer}"}
        return {"success": True}

    def _handler_memory_get(self, payload: dict) -> dict:
        key = payload.get("key")
        layer = payload.get("layer", "short_term")
        if key is None:
            return {"error": "key required"}
        if layer == "short_term":
            value = self.memory.short_term_get(key)
        elif layer == "long_term":
            value = self.memory.long_term_get(key)
        elif layer == "project":
            value = self.memory.project_get(key)
        else:
            return {"error": f"unknown layer: {layer}"}
        return {"key": key, "value": value}

    def _handler_memory_episodic_add(self, payload: dict) -> dict:
        content = payload.get("content")
        tags = payload.get("tags", [])
        if not content:
            return {"error": "content required"}
        self.memory.episodic_add(content, tags)
        return {"success": True}

    def _handler_self_improvement_propose(self, payload: dict) -> dict:
        path = payload.get("path")
        new_content = payload.get("new_content")
        if not path or new_content is None:
            return {"error": "path and new_content required"}
        record = self.self_improvement.propose_change(path, new_content)
        return record

    def _handler_self_improvement_test(self, payload: dict) -> dict:
        path = payload.get("path")
        new_content = payload.get("new_content")
        if not path or new_content is None:
            return {"error": "path and new_content required"}
        ok = self.self_improvement.test_in_sandbox(path, new_content)
        return {"success": ok}

    def _handler_self_improvement_apply(self, payload: dict) -> dict:
        change_id = payload.get("change_id")
        new_content = payload.get("new_content")
        verify = payload.get("verify", True)
        if not change_id or new_content is None:
            return {"error": "change_id and new_content required"}
        ok = self.self_improvement.apply_if_verified(change_id, new_content, verify)
        return {"success": ok}

    def _handler_system_status(self, payload: dict) -> dict:
        return {
            "running": self.running,
            "reasoning": self.reasoning.is_running(),
            "executor": self.executor.is_running(),
            "browser": self.browser.is_available(),
            "goals": len(self.goal_manager.active_goals()),
            "memory_episodic": len(self.memory.episodic_recent(limit=1000)),
        }

    def start(self):
        """Start the autonomous Philbert system."""
        if self.running:
            return
        self.running = True

        # Start background services
        self.resource_monitor.start()
        self.executor.start()
        self.browser.start()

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
