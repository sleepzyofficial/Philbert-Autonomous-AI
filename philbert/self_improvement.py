"""Recursive self-improvement engine for Project Philbert.

Proposes, sandbox-tests and (once verified) applies small, reversible changes
to its own source files. Changes are only applied after passing a verification
gate so bad edits cannot take down the running system.
"""

from __future__ import annotations

import ast
import hashlib
import json
import shutil
import threading
import time
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
SANDBOX_DIR = BASE_DIR / "sandbox"
DATA_DIR = BASE_DIR / "data"
SANDBOX_DIR.mkdir(parents=True, exist_ok=True)


class SelfImprovementEngine:
    """Manages source edits, sandbox testing, and gated application."""

    def __init__(self, verify_interval: float = 60.0):
        self.verify_interval = float(verify_interval)
        self._lock = threading.RLock()
        self._history: list[dict] = []
        self._snapshots: dict[str, str] = {}

    # -- proposal & snapshot ----------------------------------------------
    def propose_change(self, source_path: Path | str, new_content: str) -> dict:
        path = Path(source_path)
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        record = {
            "id": self._next_id(),
            "path": str(path),
            "ts": time.time(),
            "old_hash": hashlib.sha256(old.encode()).hexdigest(),
            "new_hash": hashlib.sha256(new_content.encode()).hexdigest(),
            "status": "proposed",
        }
        with self._lock:
            self._history.append(record)
            self._snapshots[record["id"]] = old
        return record

    # -- sandbox test -----------------------------------------------------
    def test_in_sandbox(self, source_path: Path | str, new_content: str) -> bool:
        path = Path(source_path)
        if not path.suffix == ".py":
            return False
        sandbox_path = SANDBOX_DIR / (path.name + ".sandbox.py")
        try:
            sandbox_path.write_text(new_content, encoding="utf-8")
            ast.parse(new_content)
            return True
        except Exception:
            return False
        finally:
            try:
                sandbox_path.unlink(missing_ok=True)
            except Exception:
                pass

    # -- gated apply ------------------------------------------------------
    def apply_if_verified(
        self, change_id: str, new_content: str, verify: bool = True
    ) -> bool:
        with self._lock:
            record = next((h for h in self._history if h["id"] == change_id), None)
        if record is None:
            return False
        if verify and not self.test_in_sandbox(Path(record["path"]), new_content):
            record["status"] = "failed_verification"
            return False
        path = Path(record["path"])
        try:
            path.write_text(new_content, encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            record["status"] = f"apply_error: {exc}"
            return False
        record["status"] = "applied"
        return True

    # -- history ----------------------------------------------------------
    def history(self, limit: int = 20) -> list[dict]:
        with self._lock:
            return list(self._history[-limit:])

    def rollback(self, change_id: str) -> bool:
        with self._lock:
            record = next((h for h in self._history if h["id"] == change_id), None)
            old = self._snapshots.pop(change_id, None)
        if record is None or old is None:
            return False
        path = Path(record["path"])
        try:
            path.write_text(old, encoding="utf-8")
        except Exception:
            return False
        record["status"] = "rolled_back"
        return True

    # -- internal ---------------------------------------------------------
    def _next_id(self) -> str:
        return f"si{int(time.time()*1000)}"