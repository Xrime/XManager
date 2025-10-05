from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional


@dataclass
class PasswordRecord:
    """Represents a single credential stored in the vault."""

    id: int
    site: str
    username: str
    password: bytes
    created_at: str
    updated_at: Optional[str]


@dataclass
class SecretRecord:
    """Represents a secure note stored in XLink."""

    id: int
    title: str
    content: bytes
    created_at: str
    updated_at: Optional[str]


class Database:
    """Thin SQLite wrapper that creates and queries the local vault database."""

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        project_root = Path(__file__).resolve().parents[1]
        self.db_path = Path(db_path) if db_path else project_root / "vault.db"
        self._ensure_database()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_database(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    master_hash TEXT NOT NULL,
                    display_name TEXT
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS passwords (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    site TEXT NOT NULL,
                    username TEXT NOT NULL,
                    password BLOB NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS secrets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    content BLOB NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT
                )
                """
            )
            conn.commit()

            cursor.execute("PRAGMA table_info(users)")
            columns = {row[1] for row in cursor.fetchall()}
            if "display_name" not in columns:
                cursor.execute("ALTER TABLE users ADD COLUMN display_name TEXT")
                conn.commit()

    # Vault password helpers --------------------------------------------------
    def get_master_hash(self) -> Optional[str]:
        with self._connect() as conn:
            cursor = conn.execute("SELECT master_hash FROM users WHERE id = 1")
            row = cursor.fetchone()
            return row["master_hash"] if row else None

    def set_master_hash(self, master_hash: str, display_name: Optional[str] = None) -> None:
        with self._connect() as conn:
            cursor = conn.cursor()
            row = cursor.execute("SELECT id FROM users WHERE id = 1").fetchone()
            if row is None:
                cursor.execute(
                    "INSERT INTO users (id, master_hash, display_name) VALUES (1, ?, ?)",
                    (master_hash, display_name),
                )
            else:
                if display_name is None:
                    cursor.execute(
                        "UPDATE users SET master_hash = ? WHERE id = 1",
                        (master_hash,),
                    )
                else:
                    cursor.execute(
                        "UPDATE users SET master_hash = ?, display_name = ? WHERE id = 1",
                        (master_hash, display_name),
                    )
            conn.commit()

    def get_display_name(self) -> Optional[str]:
        with self._connect() as conn:
            cursor = conn.execute("SELECT display_name FROM users WHERE id = 1")
            row = cursor.fetchone()
            if not row:
                return None
            value = row["display_name"]
            return value if value else None

    def set_display_name(self, display_name: str) -> None:
        with self._connect() as conn:
            cursor = conn.cursor()
            row = cursor.execute("SELECT id FROM users WHERE id = 1").fetchone()
            if row is None:
                raise ValueError("Vault password must be set before updating display name")
            cursor.execute(
                "UPDATE users SET display_name = ? WHERE id = 1",
                (display_name,),
            )
            conn.commit()

    # Password CRUD helpers ---------------------------------------------------
    def add_password(self, site: str, username: str, password_blob: bytes) -> int:
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO passwords (site, username, password) VALUES (?, ?, ?)",
                (site, username, sqlite3.Binary(password_blob)),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def update_password(
        self,
        record_id: int,
        site: str,
        username: str,
        password_blob: bytes,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE passwords
                SET site = ?, username = ?, password = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (site, username, sqlite3.Binary(password_blob), record_id),
            )
            conn.commit()

    def delete_password(self, record_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM passwords WHERE id = ?", (record_id,))
            conn.commit()

    def fetch_passwords(self, search: Optional[str] = None) -> List[PasswordRecord]:
        query = "SELECT * FROM passwords"
        params: Iterable[object] = ()
        if search:
            query += " WHERE site LIKE ? OR username LIKE ?"
            wildcard = f"%{search}%"
            params = (wildcard, wildcard)
        query += " ORDER BY site COLLATE NOCASE"

        with self._connect() as conn:
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            return [
                PasswordRecord(
                    id=row["id"],
                    site=row["site"],
                    username=row["username"],
                    password=bytes(row["password"]),
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                )
                for row in rows
            ]

    def count_passwords(self) -> int:
        with self._connect() as conn:
            cursor = conn.execute("SELECT COUNT(*) AS count FROM passwords")
            row = cursor.fetchone()
            return int(row["count"]) if row else 0

    # Secret note helpers ---------------------------------------------------
    def add_secret(self, title: str, content_blob: bytes) -> int:
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO secrets (title, content) VALUES (?, ?)",
                (title, sqlite3.Binary(content_blob)),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def update_secret(self, record_id: int, title: str, content_blob: bytes) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE secrets
                SET title = ?, content = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (title, sqlite3.Binary(content_blob), record_id),
            )
            conn.commit()

    def delete_secret(self, record_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM secrets WHERE id = ?", (record_id,))
            conn.commit()

    def fetch_secrets(self, search: Optional[str] = None) -> List[SecretRecord]:
        query = "SELECT * FROM secrets"
        params: Iterable[object] = ()
        if search:
            query += " WHERE title LIKE ?"
            wildcard = f"%{search}%"
            params = (wildcard,)
        query += " ORDER BY created_at DESC"

        with self._connect() as conn:
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            return [
                SecretRecord(
                    id=row["id"],
                    title=row["title"],
                    content=bytes(row["content"]),
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                )
                for row in rows
            ]

    def count_secrets(self) -> int:
        with self._connect() as conn:
            cursor = conn.execute("SELECT COUNT(*) AS count FROM secrets")
            row = cursor.fetchone()
            return int(row["count"]) if row else 0
