"""Communication system for Project Philbert.

Supports initiated outbound notifications delivered through a registered
callback, plus responses to inbound messages.
"""

from __future__ import annotations

import threading
from collections import deque
from typing import Callable, Optional


class CommunicationSystem:
    """Simple notification system with optional callback and responses."""

    def __init__(self):
        self._callback: Optional[Callable[[str], None]] = None
        self._respond_callback: Optional[Callable[[str], str]] = None
        self._lock = threading.RLock()
        self._notifications: deque[str] = deque()
        self.max_notifications = 1000

    def set_callback(self, callback: Callable[[str], None]) -> None:
        self._callback = callback

    def set_respond_callback(self, callback: Callable[[str], str]) -> None:
        self._respond_callback = callback

    def notify(self, message: str) -> None:
        with self._lock:
            self._notifications.append(str(message))
            if len(self._notifications) > self.max_notifications:
                self._notifications.popleft()
        if self._callback is not None:
            try:
                self._callback(str(message))
            except Exception:
                pass

    def respond(self, message: str) -> str:
        """Generate and store a response to an inbound message."""
        response = ""
        if self._respond_callback is not None:
            try:
                response = str(self._respond_callback(message))
            except Exception:
                response = ""
        if not response:
            response = f"I received your message: {message}"
        with self._lock:
            self._notifications.append(f"Philbert: {response}")
            if len(self._notifications) > self.max_notifications:
                self._notifications.popleft()
        return response

    def pop_notifications(self) -> list[str]:
        with self._lock:
            out = list(self._notifications)
            self._notifications.clear()
        return out

    def recent(self, limit: int = 50) -> list[str]:
        with self._lock:
            return list(self._notifications)[-limit:]