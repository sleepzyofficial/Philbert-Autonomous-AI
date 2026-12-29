"""Persistent memory store for Project Philbert.

SQLite-backed memory with short-term, long-term, project, episodic and semantic
layers. All values are JSON-serialised so callers can store arbitrary Python
data structures.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Iterable, Optional

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DEFAULT_DB_PATH = DATA_DIR / "memory.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (
    namespace TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    updated REAL NOT NULL,
    PRIMARY KEY (namespace, key)
);
CREATE TABLE IF NOT EXISTS episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL,
    tags TEXT NOT NULL,
    importance REAL NOT NULL,
    created REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS semantic (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT NOT NULL,
    predicate TEXT NOT NULL,
    object TEXT NOT NULL,
    confidence REAL NOT NULL,
    created REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_episodes_created ON episodes(created);
CREATE INDEX IF NOT EXISTS idx_semantic_subject ON semantic(subject);
"""


class MemoryStore:
    """Thread-safe SQLite memory store."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    # -- internal helpers -------------------------------------------------
    def _put(self, namespace: str, key: str, value: Any) -> None:
        encoded = json.dumps(value, default=str)
        now = time.time()
        with self._lock:
            self._conn.execute(
                "INSERT INTO kv (namespace, key, value, updated) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(namespace, key) DO UPDATE SET value=excluded.value, updated=excluded.updated",
                (namespace, key, encoded, now),
            )
            self._conn.commit()

    def _get(self, namespace: str, key: str, default: Any = None) -> Any:
        with self._lock:
            row = self._conn.execute(
                "SELECT value FROM kv WHERE namespace=? AND key=?", (namespace, key)
            ).fetchone()
        if row is None:
            return default
        return json.loads(row["value"])

    def _keys(self, namespace: str) -> list[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT key FROM kv WHERE namespace=? ORDER BY updated DESC", (namespace,)
            ).fetchall()
        return [r["key"] for r in rows]

    # -- key/value layers -------------------------------------------------
    def short_term_put(self, key: str, value: Any) -> None:
        self._put("short_term", key, value)

    def short_term_get(self, key: str, default: Any = None) -> Any:
        return self._get("short_term", key, default)

    def long_term_put(self, key: str, value: Any) -> None:
        self._put("long_term", key, value)

    def long_term_get(self, key: str, default: Any = None) -> Any:
        return self._get("long_term", key, default)

    def project_put(self, key: str, value: Any) -> None:
        self._put("project", key, value)

    def project_get(self, key: str, default: Any = None) -> Any:
        return self._get("project", key, default)

    def keys(self, namespace: str) -> list[str]:
        return self._keys(namespace)

    # -- episodic memory --------------------------------------------------
    def episodic_add(
        self, content: str, tags: Iterable[str] = (), importance: float = 0.5
    ) -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO episodes (content, tags, importance, created) VALUES (?, ?, ?, ?)",
                (content, json.dumps(list(tags)), float(importance), time.time()),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def episodic_recent(self, limit: int = 10) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, content, tags, importance, created FROM episodes "
                "ORDER BY created DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "content": r["content"],
                "tags": json.loads(r["tags"]),
                "importance": r["importance"],
                "created": r["created"],
            }
            for r in rows
        ]

    # -- semantic memory --------------------------------------------------
    def semantic_add(
        self, subject: str, predicate: str, obj: str, confidence: float = 0.5
    ) -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO semantic (subject, predicate, object, confidence, created) "
                "VALUES (?, ?, ?, ?, ?)",
                (subject, predicate, obj, float(confidence), time.time()),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def semantic_query(self, subject: Optional[str] = None) -> list[dict]:
        with self._lock:
            if subject is None:
                rows = self._conn.execute(
                    "SELECT subject, predicate, object, confidence FROM semantic "
                    "ORDER BY confidence DESC"
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT subject, predicate, object, confidence FROM semantic "
                    "WHERE subject=? ORDER BY confidence DESC",
                    (subject,),
                ).fetchall()
        return [dict(r) for r in rows]

    # -- maintenance ------------------------------------------------------
    def backup(self, destination: Path | str) -> str:
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            self._conn.commit()
            shutil.copyfile(self.db_path, dest)
        return str(dest)

    def clear_short_term(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM kv WHERE namespace='short_term'")
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass


memory = MemoryStore()
