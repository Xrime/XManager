from __future__ import annotations

from typing import Optional

import bcrypt

from .db import Database


class AuthManager:
    """Handles vault password creation and verification."""

    MIN_PASSWORD_LENGTH = 12

    def __init__(self, database: Database) -> None:
        self.database = database

    def is_master_password_set(self) -> bool:
        return self.database.get_master_hash() is not None

    def set_master_password(
        self,
        password: str,
        confirm_password: str,
        display_name: Optional[str] = None,
    ) -> None:
        if password != confirm_password:
            raise ValueError("Passwords do not match")
        if len(password) < self.MIN_PASSWORD_LENGTH:
            raise ValueError(
                f"Vault password must be at least {self.MIN_PASSWORD_LENGTH} characters long"
            )

        cleaned_name: Optional[str] = None
        if display_name is not None:
            cleaned_name = display_name.strip()
            if not cleaned_name:
                raise ValueError("Please provide your name")
        elif self.database.get_master_hash() is None:
            raise ValueError("Please provide your name")

        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
        self.database.set_master_hash(hashed.decode("utf-8"), cleaned_name)

    def verify_master_password(self, password: str) -> bool:
        stored_hash = self.database.get_master_hash()
        if stored_hash is None:
            return False
        try:
            return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
        except ValueError:
            # Stored hash is in an unexpected format
            return False

    def change_master_password(
        self,
        current_password: str,
        new_password: str,
        confirm_password: str,
    ) -> None:
        if not self.verify_master_password(current_password):
            raise ValueError("Current password is incorrect")
        self.set_master_password(new_password, confirm_password)

    def get_display_name(self) -> Optional[str]:
        return self.database.get_display_name()

    def update_display_name(self, display_name: str) -> None:
        cleaned = display_name.strip()
        if not cleaned:
            raise ValueError("Name cannot be empty")
        if not self.is_master_password_set():
            raise ValueError("Set a vault password before choosing a name")
        self.database.set_display_name(cleaned)
