"""Goal management for Project Philbert.

Tracks objectives with priorities and an unfinished-activity queue that the
reasoning loop draws from when it decides what to do next.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@dataclass
class Goal:
    id: str
    title: str
    priority: float = 0.5
    status: str = "open"  # open | active | done | abandoned
    created: float = field(default_factory=time.time)
    progress: float = 0.0
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "priority": self.priority,
            "status": self.status,
            "created": self.created,
            "progress": self.progress,
            "notes": list(self.notes),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Goal":
        return cls(
            id=data["id"],
            title=data["title"],
            priority=float(data.get("priority", 0.5)),
            status=data.get("status", "open"),
            created=float(data.get("created", time.time())),
            progress=float(data.get("progress", 0.0)),
            notes=list(data.get("notes", [])),
        )


class GoalManager:
    """In-memory goal store backed by a JSON file for persistence."""

    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path is not None else DATA_DIR / "goals.json"
        self._lock = threading.RLock()
        self._goals: dict[str, Goal] = {}
        self._queue: list[str] = []
        self._counter = 0
        self._load()

    # -- persistence ------------------------------------------------------
    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        for item in data.get("goals", []):
            goal = Goal.from_dict(item)
            self._goals[goal.id] = goal
        self._queue = list(data.get("queue", []))
        self._counter = int(data.get("counter", 0))

    def _save(self) -> None:
        payload = {
            "goals": [g.to_dict() for g in self._goals.values()],
            "queue": self._queue,
            "counter": self._counter,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # -- goals ------------------------------------------------------------
    def add_goal(self, title: str, priority: float = 0.5) -> Goal:
        with self._lock:
            self._counter += 1
            goal_id = f"g{self._counter}"
            goal = Goal(id=goal_id, title=title, priority=float(priority))
            self._goals[goal_id] = goal
            self._queue.append(goal_id)
            self._save()
            return goal

    def get(self, goal_id: str) -> Optional[Goal]:
        with self._lock:
            return self._goals.get(goal_id)

    def all_goals(self) -> list[Goal]:
        with self._lock:
            return list(self._goals.values())

    def active_goals(self) -> list[Goal]:
        with self._lock:
            return [
                g for g in self._goals.values() if g.status in ("open", "active")
            ]

    def next_goal(self) -> Optional[Goal]:
        """Return the highest-priority unfinished goal."""
        with self._lock:
            candidates = self.active_goals()
            if not candidates:
                return None
            return max(candidates, key=lambda g: g.priority)

    def complete_goal(self, goal_id: str) -> bool:
        with self._lock:
            goal = self._goals.get(goal_id)
            if goal is None:
                return False
            goal.status = "done"
            goal.progress = 1.0
            self._queue = [q for q in self._queue if q != goal_id]
            self._save()
            return True

    def update_progress(self, goal_id: str, progress: float, note: str | None = None) -> bool:
        with self._lock:
            goal = self._goals.get(goal_id)
            if goal is None:
                return False
            goal.progress = max(0.0, min(1.0, float(progress)))
            if note is not None:
                goal.notes.append(note)
            self._save()
            return True

    # -- unfinished-activity queue ----------------------------------------
    def enqueue(self, goal_id: str) -> None:
        with self._lock:
            if goal_id in self._goals and goal_id not in self._queue:
                self._queue.append(goal_id)
                self._save()

    def pending_queue(self) -> list[str]:
        with self._lock:
            return [q for q in self._queue if self._goals.get(q) and self._goals[q].status != "done"]

    def pop_queue(self) -> Optional[Goal]:
        with self._lock:
            while self._queue:
                goal_id = self._queue.pop(0)
                goal = self._goals.get(goal_id)
                if goal and goal.status != "done":
                    self._save()
                    return goal
            return None

    def close(self) -> None:
        with self._lock:
            self._save()
