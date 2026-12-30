"""Autonomous reasoning loop for Project Philbert.

Continuous think->decide->act cycle driven by goals, memory, resources and the
task executor.
"""

from __future__ import annotations

import os
import threading
import time
from typing import Optional

from .goals import GoalManager
from .memory import MemoryStore


class ReasoningEngine:
    """Background autonomous think/decide/act loop."""

    def __init__(self, philbert, goal_manager: Optional[GoalManager] = None, memory: Optional[MemoryStore] = None):
        self.philbert = philbert
        self.goal_manager = goal_manager or GoalManager()
        self.memory = memory or MemoryStore()
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._interval = 10.0
        self._running = threading.Event()

        # LLM config
        self._api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("QWEN_API_KEY")
        self._base_url = os.environ.get("OPENAI_BASE_URL") or os.environ.get("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-v1")
        self._model = os.environ.get("PHILBERT_MODEL", "qwen-max")

    # -- lifecycle --------------------------------------------------------
    def start(self) -> None:
        if self._running.is_set():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="philbert-reasoning", daemon=True)
        self._running.set()
        self._thread.start()

    def stop(self) -> None:
        if not self._running.is_set():
            return
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
        self._running.clear()

    def is_running(self) -> bool:
        return self._running.is_set()

    # -- LLM reasoning ----------------------------------------------------
    def _llm_decide(self, goal, available_tools: str) -> str:
        """Use LLM to decide the next action for a goal."""
        if not self._api_key:
            return "no_llm"

        try:
            from openai import OpenAI
            client = OpenAI(api_key=self._api_key, base_url=self._base_url)

            recent_episodes = self.memory.episodic_recent(limit=5)
            context_lines = [ep["content"] for ep in reversed(recent_episodes)]
            context_str = "\n".join(context_lines)

            system_prompt = (
                "You are Philbert's autonomous reasoning engine. Given a goal and context, "
                "decide the single best next action. Respond with ONLY the action name.\n"
                f"Available tools: {available_tools}\n"
                f"Recent context:\n{context_str}"
            )

            user_prompt = f"Goal: {goal.title}\nDescription: {goal.description}\nPriority: {goal.priority}\nProgress: {goal.progress:.0%}"

            response = client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=50,
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
        except Exception:
            return "error"

    # -- single cycle -----------------------------------------------------
    def think(self) -> None:
        """Decide the next action based on pending goals using LLM."""
        goal = self.goal_manager.pop_queue()
        if goal is None:
            goal = self.goal_manager.next_goal()
        if goal is not None:
            self.memory.short_term_put("current_goal", goal.to_dict())
            self.memory.episodic_add(f"considering goal: {goal.title}", tags=["reasoning"])

            # Use LLM to decide next action
            available = "browser, executor, goal_manager, memory, self_improvement"
            action = self._llm_decide(goal, available)
            self.memory.short_term_put("decided_action", action)
            self.memory.episodic_add(f"decided action for '{goal.title}': {action}", tags=["reasoning"])

    def act(self) -> None:
        """Execute the decided action via the executor."""
        current = self.memory.short_term_get("current_goal")
        action = self.memory.short_term_get("decided_action")
        if current is None or action is None:
            return
        self.memory.short_term_put("last_act", {"goal": current, "action": action})
        # Actual execution delegated to executor loop; reasoning just decides

    # -- worker loop ------------------------------------------------------
    def _run(self) -> None:
        while not self._stop.wait(self._interval):
            try:
                self.think()
                self.act()
            except Exception:
                # keep the loop alive
                pass