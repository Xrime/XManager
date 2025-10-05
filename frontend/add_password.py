from __future__ import annotations
import tkinter as tk
from tkinter import messagebox, ttk
from backend.crypto import CryptoManager
from backend.db import Database
from backend.password_gen import PasswordOptions, generate_password
from .utils_ui import center_window, make_primary_button


class AddPasswordDialog:
    def __init__(
        self,
        master: tk.Misc,
        database: Database,
        crypto_manager: CryptoManager,
        *,
        on_saved,
    ) -> None:
        self.database = database
        self.crypto = crypto_manager
        self.on_saved = on_saved
        self.window = tk.Toplevel(master)
        self.window.title("Add Credential")
        self.window.transient(master)
        self.window.grab_set()
        center_window(self.window, 420, 320)
        self.site_var = tk.StringVar()
        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()
        self.show_password = tk.BooleanVar(value=False)
        self._build_ui()

    def _build_ui(self) -> None:
        container = ttk.Frame(self.window, padding=20)
        container.pack(fill="both", expand=True)
        ttk.Label(container, text="Website / Application").grid(row=0, column=0, sticky="w")
        ttk.Entry(container, textvariable=self.site_var, width=40).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Label(container, text="Username / Email").grid(row=2, column=0, sticky="w")
        ttk.Entry(container, textvariable=self.username_var, width=40).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Label(container, text="Password").grid(row=4, column=0, sticky="w")
        password_entry = ttk.Entry(container, textvariable=self.password_var, width=40, show="*")
        password_entry.grid(row=5, column=0, sticky="ew", pady=(0, 6))
        reveal_check = ttk.Checkbutton(
            container,
            text="Show password",
            variable=self.show_password,
            command=lambda: password_entry.configure(show="" if self.show_password.get() else "*"),
        )
        reveal_check.grid(row=5, column=1, sticky="w")
        generate_btn = ttk.Button(
            container,
            text="Generate",
            command=self._handle_generate,
        )
        generate_btn.grid(row=6, column=0, sticky="w", pady=(0, 10))
        button_row = ttk.Frame(container)
        button_row.grid(row=7, column=0, columnspan=2, sticky="ew")
        button_row.columnconfigure(0, weight=1)
        button_row.columnconfigure(1, weight=1)
        make_primary_button(button_row, "Save", self._handle_save).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(button_row, text="Cancel", command=self.window.destroy).grid(row=0, column=1, sticky="ew", padx=(6, 0))
        for i in range(8):
            container.rowconfigure(i, pad=5)
        container.columnconfigure(0, weight=1)
        self.window.bind("<Return>", lambda _event: self._handle_save())





    # UI handlers -------------------------------------------------------------
    def _handle_generate(self) -> None:
        try:
            password = generate_password(PasswordOptions())
            self.password_var.set(password)
        except ValueError as exc:
            messagebox.showerror("Password Generator", str(exc), parent=self.window)




    def _handle_save(self) -> None:
        site = self.site_var.get().strip()
        username = self.username_var.get().strip()
        password = self.password_var.get()

        if not site or not username or not password:
            messagebox.showwarning("Missing information", "Please fill in all fields.", parent=self.window)
            return
        encrypted = self.crypto.encrypt(password)
        self.database.add_password(site, username, encrypted)
        messagebox.showinfo("Saved", "Credential stored successfully!", parent=self.window)
        if callable(self.on_saved):
            self.on_saved()
        self.window.destroy()
