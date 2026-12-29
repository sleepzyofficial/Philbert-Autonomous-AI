"""Background task execution for Project Philbert.

Runs registered handlers on a worker thread and keeps a queue of autonomous
tasks. Handlers are plain callables that take the task payload and return a
result.
"""

from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


@dataclass
class Task:
    name: str
    payload: Any = None
    created: float = field(default_factory=time.time)
    status: str = "queued"  # queued | running | done | error
    result: Any = None
    error: Optional[str] = None


class Executor:
    """Background task runner with handler registration."""

    def __init__(self):
        self._handlers: dict[str, Callable[[Any], Any]] = {}
        self._queue: "queue.Queue[Task]" = queue.Queue()
        self._history: list[Task] = []
        self._lock = threading.RLock()
        self._worker: Optional[threading.Thread] = None
        self._running = threading.Event()
        self._stop_event = threading.Event()

    # -- handler registration --------------------------------------------
    def register_handler(self, name: str, handler: Callable[[Any], Any]) -> None:
        with self._lock:
            self._handlers[name] = handler

    def handlers(self) -> list[str]:
        with self._lock:
            return list(self._handlers)

    # -- task submission --------------------------------------------------
    def submit(self, name: str, payload: Any = None) -> Task:
        with self._lock:
            task = Task(name=name, payload=payload)
            self._history.append(task)
            self._queue.put(task)
            return task

    def history(self, limit: int = 20) -> list[Task]:
        with self._lock:
            return list(self._history[-limit:])

    # -- lifecycle --------------------------------------------------------
    def start(self) -> None:
        if self._running.is_set():
            return
        self._stop_event.clear()
        self._worker = threading.Thread(target=self._run, name="philbert-executor", daemon=True)
        self._running.set()
        self._worker.start()

    def stop(self) -> None:
        if not self._running.is_set():
            return
        self._stop_event.set()
        self._queue.put(None)  # type: ignore[arg-type]
        if self._worker is not None:
            self._worker.join(timeout=2.0)
        self._running.clear()

    def is_running(self) -> bool:
        return self._running.is_set()

    # -- worker loop ------------------------------------------------------
    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                task = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            if task is None:
                break
            self._execute(task)

    def _execute(self, task: Task) -> None:
        with self._lock:
            handler = self._handlers.get(task.name)
        if handler is None:
            task.status = "error"
            task.error = f"no handler registered for '{task.name}'"
            return
        task.status = "running"
        try:
            task.result = handler(task.payload)
            task.status = "done"
        except Exception as exc:  # noqa: BLE001 - report handler failures
            task.status = "error"
            task.error = repr(exc)
