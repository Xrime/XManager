from __future__ import annotations

import base64
import tkinter as tk
from tkinter import messagebox, ttk

from backend.crypto import CryptoManager
from backend.db import Database, PasswordRecord
from .utils_ui import center_window, make_primary_button


class VaultViewer:
    """Displays stored credentials with search, copy, and delete actions."""

    def __init__(
        self,
        master: tk.Misc,
        database: Database,
        crypto_manager: CryptoManager,
    ) -> None:
        self.database = database
        self.crypto = crypto_manager

        self.window = tk.Toplevel(master)
        self.window.title("Password Vault")
        self.window.transient(master)
        center_window(self.window, 680, 420)

        self.search_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Select an entry to copy or delete.")
        self._record_cache: dict[str, PasswordRecord] = {}

        self._build_ui()
        self._populate_records()

    def _build_ui(self) -> None:
        container = ttk.Frame(self.window, padding=16)
        container.pack(fill="both", expand=True)

        search_row = ttk.Frame(container)
        search_row.pack(fill="x", pady=(0, 10))

        ttk.Label(search_row, text="Search").pack(side="left")
        search_entry = ttk.Entry(search_row, textvariable=self.search_var)
        search_entry.pack(side="left", fill="x", expand=True, padx=(8, 8))
        search_entry.bind("<KeyRelease>", lambda _e: self._populate_records())

        ttk.Button(search_row, text="Clear", command=self._clear_search).pack(side="left")

        columns = ("site", "username", "created_at")
        self.tree = ttk.Treeview(container, columns=columns, show="headings")
        self.tree.heading("site", text="Site / Application")
        self.tree.heading("username", text="Username")
        self.tree.heading("created_at", text="Created")
        self.tree.column("site", width=240)
        self.tree.column("username", width=200)
        self.tree.column("created_at", width=140)
        self.tree.pack(fill="both", expand=True)

        button_row = ttk.Frame(container)
        button_row.pack(fill="x", pady=(10, 0))

        make_primary_button(button_row, "Copy Username", self._copy_username).pack(side="left")
        ttk.Button(button_row, text="Copy Password", command=self._copy_password).pack(side="left", padx=(8, 0))
        ttk.Button(button_row, text="Delete", command=self._delete_record).pack(side="left", padx=(8, 0))
        ttk.Button(button_row, text="Export Selected", command=self._export_selected).pack(side="right")

        status_bar = ttk.Label(container, textvariable=self.status_var)
        status_bar.pack(fill="x", pady=(12, 0))

    # Helpers -----------------------------------------------------------------
    def _clear_search(self) -> None:
        self.search_var.set("")
        self._populate_records()

    def _populate_records(self) -> None:
        search_term = self.search_var.get().strip() or None
        records = self.database.fetch_passwords(search_term)

        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self._record_cache.clear()

        for record in records:
            iid = str(record.id)
            self.tree.insert(
                "",
                "end",
                iid=iid,
                values=(record.site, record.username, record.created_at.split(" ")[0]),
            )
            self._record_cache[iid] = record

        self.status_var.set(f"Showing {len(records)} record(s).")

    def _get_selected_record(self) -> PasswordRecord | None:
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Vault", "Select a record first.", parent=self.window)
            return None
        iid = selection[0]
        return self._record_cache.get(iid)

    def _copy_username(self) -> None:
        record = self._get_selected_record()
        if not record:
            return
        self.window.clipboard_clear()
        self.window.clipboard_append(record.username)
        self.status_var.set(f"Copied username for {record.site}.")

    def _copy_password(self) -> None:
        record = self._get_selected_record()
        if not record:
            return
        password = self.crypto.decrypt(record.password)
        self.window.clipboard_clear()
        self.window.clipboard_append(password)
        self.status_var.set(f"Copied password for {record.site} to clipboard.")

    def _delete_record(self) -> None:
        record = self._get_selected_record()
        if not record:
            return
        confirm = messagebox.askyesno(
            "Delete Credential",
            f"Delete saved password for {record.site}?",
            parent=self.window,
        )
        if not confirm:
            return
        self.database.delete_password(record.id)
        self._populate_records()
        self.status_var.set(f"Deleted credential for {record.site}.")

    def _export_selected(self) -> None:
        record = self._get_selected_record()
        if not record:
            return
        encrypted_b64 = base64.urlsafe_b64encode(record.password).decode("utf-8")
        self.window.clipboard_clear()
        self.window.clipboard_append(encrypted_b64)
        self.status_var.set("Encrypted payload copied. You can share it securely.")
