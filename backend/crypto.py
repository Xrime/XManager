from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken

_KEY_ENV_VAR = "PASSWORD_MANAGER_KEY"
_KEY_FILENAME = "vault.key"


class CryptoManager:
    """Handles encryption key lifecycle and Fernet operations."""

    def __init__(self, key_path: Optional[Path | str] = None) -> None:
        project_root = Path(__file__).resolve().parents[1]
        self.key_path = Path(key_path) if key_path else project_root / _KEY_FILENAME
        self._key = self._load_or_create_key()
        self._cipher = Fernet(self._key)

    def _load_or_create_key(self) -> bytes:
        env_key = os.getenv(_KEY_ENV_VAR)
        if env_key:
            return env_key.encode("utf-8")

        if self.key_path.exists():
            return self.key_path.read_bytes().strip()

        key = Fernet.generate_key()
        self._persist_key(key)
        return key

    def _persist_key(self, key: bytes) -> None:
        self.key_path.parent.mkdir(parents=True, exist_ok=True)
        self.key_path.write_bytes(key)
        try:
            # Best-effort attempt to restrict permissions (may fail on Windows)
            os.chmod(self.key_path, 0o600)
        except OSError:
            pass

    @property
    def key(self) -> bytes:
        return self._key

    def encrypt(self, plaintext: str) -> bytes:
        if isinstance(plaintext, str):
            data = plaintext.encode("utf-8")
        else:
            raise TypeError("plaintext must be a string")
        return self._cipher.encrypt(data)

    def decrypt(self, token: bytes) -> str:
        try:
            decrypted = self._cipher.decrypt(token)
        except InvalidToken as exc:
            raise ValueError("Failed to decrypt password: invalid token") from exc
        return decrypted.decode("utf-8")

    def rotate_key(self) -> None:
        """Generates a new key and persists it. Does not re-encrypt existing passwords."""
        key = Fernet.generate_key()
        self._persist_key(key)
        self._key = key
        self._cipher = Fernet(self._key)
