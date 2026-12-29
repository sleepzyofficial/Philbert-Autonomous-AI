"""Secret priority authentication for Project Philbert.

No secret is stored in the source tree. A secret is supplied at runtime (via
the environment variable PHILBERT_SECRET or a secret file) and only its salted
SHA-256 digest is persisted. Verification uses a constant-time comparison.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
ENV_VAR = "PHILBERT_SECRET"


class PriorityAuth:
    """Hash-only secret verification for privileged instructions."""

    def __init__(self, secret_hash_path: Path | str | None = None):
        self.secret_hash_path = (
            Path(secret_hash_path) if secret_hash_path is not None else DATA_DIR / "secret.sha256"
        )
        self._salt = b""
        self._digest = b""
        self._load_or_initialize()

    # -- initialization ---------------------------------------------------
    def _load_or_initialize(self) -> None:
        env_secret = os.environ.get(ENV_VAR)
        if self.secret_hash_path.exists():
            raw = self.secret_hash_path.read_text(encoding="utf-8").strip()
            if ":" in raw:
                salt_hex, digest_hex = raw.split(":", 1)
                self._salt = bytes.fromhex(salt_hex)
                self._digest = bytes.fromhex(digest_hex)
                return
        if env_secret:
            self.set_secret(env_secret)

    def has_secret(self) -> bool:
        return bool(self._digest)

    def set_secret(self, secret: str) -> None:
        """Register a new secret. Only the salted digest is written to disk."""
        if not secret:
            raise ValueError("secret must be non-empty")
        self._salt = secrets.token_bytes(16)
        self._digest = self._hash(secret.encode("utf-8"))
        self.secret_hash_path.parent.mkdir(parents=True, exist_ok=True)
        self.secret_hash_path.write_text(
            f"{self._salt.hex()}:{self._digest.hex()}", encoding="utf-8"
        )

    # -- verification -----------------------------------------------------
    def _hash(self, data: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", data, self._salt, 100_000)

    def verify(self, candidate: str) -> bool:
        if not self._digest or candidate is None:
            return False
        computed = self._hash(candidate.encode("utf-8"))
        return hmac.compare_digest(computed, self._digest)

    def is_priority_command(self, message: str, secret: str) -> bool:
        """A message carries the secret only if the secret prefix verifies."""
        return self.verify(secret) and bool(message.strip())
