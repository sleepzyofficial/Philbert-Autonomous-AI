"""Autonomous reasoning loop for Project Philbert.

Continuous think->decide->act cycle driven by goals, memory, resources and the
task executor.
"""

from __future__ import annotations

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
        self._interval = 5.0
        self._running = threading.Event()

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

    # -- single cycle -----------------------------------------------------
    def think(self) -> None:
        """Decide the next action based on pending goals."""
        goal = self.goal_manager.pop_queue()
        if goal is None:
            goal = self.goal_manager.next_goal()
        if goal is not None:
            self.memory.short_term_put("current_goal", goal.to_dict())
            self.memory.episodic_add(f"considering goal: {goal.title}", tags=["reasoning"])

    def act(self) -> None:
        """Execute the decided action."""
        current = self.memory.short_term_get("current_goal")
        if current is None:
            return
        self.memory.short_term_put("last_act", current)

    # -- worker loop ------------------------------------------------------
    def _run(self) -> None:
        while not self._stop.wait(self._interval):
            try:
                self.think()
                self.act()
            except Exception:
                # keep the loop alive
                pass