"""Resource monitoring for Project Philbert.

Tracks CPU, RAM, disk and network usage on a background thread and notifies a
callback whenever a new sample is taken.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Any, Callable, Optional

import psutil


class ResourceMonitor:
    """Samples system resources at a fixed interval."""

    def __init__(self, interval: float = 10.0, max_samples: int = 1000):
        self.interval = float(interval)
        self.max_samples = int(max_samples)
        self._samples: deque[dict[str, Any]] = deque(maxlen=max_samples)
        self._callback: Optional[Callable[[dict[str, Any]], None]] = None
        self._lock = threading.RLock()
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._net_last: Optional[tuple[float, int, int]] = None

    # -- lifecycle --------------------------------------------------------
    def set_callback(self, callback: Callable[[dict[str, Any]], None]) -> None:
        self._callback = callback

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="philbert-resources", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._thread = None

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    # -- sampling ---------------------------------------------------------
    def sample_once(self) -> dict[str, Any]:
        return self._sample()

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            self._sample()

    def _sample(self) -> dict[str, Any]:
        now = time.time()
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        net = psutil.net_io_counters()
        sent, recv = net.bytes_sent, net.bytes_recv
        rate_sent = rate_recv = 0
        if self._net_last is not None:
            last_time, last_sent, last_recv = self._net_last
            elapsed = now - last_time
            if elapsed > 0:
                rate_sent = (sent - last_sent) / elapsed
                rate_recv = (recv - last_recv) / elapsed
        self._net_last = (now, sent, recv)

        sample: dict[str, Any] = {
            "ts": now,
            "cpu_percent": float(cpu),
            "ram_percent": float(mem.percent),
            "ram_used_bytes": int(mem.used),
            "ram_total_bytes": int(mem.total),
            "disk_percent": float(disk.percent),
            "disk_used_bytes": int(disk.used),
            "disk_total_bytes": int(disk.total),
            "net_sent_bytes": int(sent),
            "net_recv_bytes": int(recv),
            "net_sent_bytes_per_sec": rate_sent,
            "net_recv_bytes_per_sec": rate_recv,
        }
        with self._lock:
            self._samples.append(sample)
        if self._callback is not None:
            try:
                self._callback(sample)
            except Exception:
                pass
        return sample

    # -- access -----------------------------------------------------------
    def recent(self, limit: int = 10) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._samples)[-limit:]

    def latest(self) -> Optional[dict[str, Any]]:
        with self._lock:
            return self._samples[-1] if self._samples else None