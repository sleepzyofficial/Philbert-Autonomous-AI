"""Defensive security layer for Project Philbert.

Enforces hard boundaries: research is limited to authorised targets and
defensive tooling. Any operation that looks like an attack on a third-party
system or targets out-of-scope infrastructure is refused.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional


class SecurityViolation(Exception):
    """Raised when a requested operation exceeds the defensive boundary."""


@dataclass
class SecurityPolicy:
    allowed_hosts: set[str] = field(default_factory=set)
    allow_external_network: bool = False
    max_concurrent_scans: int = 1
    allowed_ports: tuple[int, ...] = (80, 443)

    def authorize_host(self, host: str) -> bool:
        if self.allow_external_network:
            return True
        return host in self.allowed_hosts


class SecurityLayer:
    """Central gate for security-relevant actions."""

    def __init__(self, policy: Optional[SecurityPolicy] = None):
        self.policy = policy or SecurityPolicy()
        self._audit: list[dict] = []

    # -- authorization ----------------------------------------------------
    def authorize_target(self, host: str) -> bool:
        host = (host or "").strip().lower()
        if not host:
            raise SecurityViolation("empty target")
        if not self.policy.authorize_host(host):
            self._record("deny", f"host not authorised: {host}")
            raise SecurityViolation(
                f"host '{host}' is not in the authorised scope; "
                "register it with SecurityPolicy.allowed_hosts or enable "
                "allow_external_network for your own systems"
            )
        self._record("allow", f"host authorised: {host}")
        return True

    def authorize_operation(self, operation: str, target: Optional[str] = None) -> bool:
        """Only defensive, read-only operations are permitted by default."""
        op = (operation or "").strip().lower()
        offensive = ("attack", "exploit", "ddos", "bruteforce", "brute_force", "inject", "flood")
        if any(word in op for word in offensive):
            self._record("deny", f"offensive operation refused: {op}")
            raise SecurityViolation(
                f"operation '{operation}' is not defensive; refusing"
            )
        if target is not None:
            self.authorize_target(target)
        self._record("allow", f"operation authorised: {op}")
        return True

    def is_defensive(self, operation: str) -> bool:
        op = (operation or "").strip().lower()
        defensive = ("scan", "audit", "inspect", "monitor", "harden", "patch", "verify", "log", "watch")
        return any(word in op for word in defensive)

    # -- audit ------------------------------------------------------------
    def _record(self, decision: str, detail: str) -> None:
        import time

        self._audit.append({"decision": decision, "detail": detail, "ts": time.time()})
        if len(self._audit) > 500:
            self._audit = self._audit[-500:]

    def audit_log(self) -> list[dict]:
        return list(self._audit)
