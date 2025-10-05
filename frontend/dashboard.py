from __future__ import annotations
import base64
import json
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from backend.auth import AuthManager
from backend.crypto import CryptoManager
from backend.db import Database
from backend.password_gen import PasswordOptions, generate_password
from .add_password import AddPasswordDialog
from .utils_ui import ThemeManager, center_window, make_primary_button
from .view_passwords import VaultViewer




class DashboardWindow(ttk.Frame):
    Auto_lock_time = 5
    def __init__(
        self,
        master: tk.Tk,
        database: Database,
        crypto_manager: CryptoManager,
        auth_manager: AuthManager,
        theme_manager: ThemeManager,
        *,
        on_lock,
    ) -> None:
        super().__init__(master, padding=24)
        self.database = database
        self.crypto = crypto_manager
        self.auth = auth_manager
        self.theme = theme_manager
        self.on_lock = on_lock
        self.master = master

        self.password_count_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Vault unlocked")
        self.dark_mode_var = tk.BooleanVar(value=self.theme.dark_mode)

        self._inactivity_job: str | None = None

        self._build_ui()
        self.pack(fill="both", expand=True)

        self.refresh_stats()
        self.reset_inactivity_timer()
        self.master.bind_all("<Any-KeyPress>", self._on_activity)
        self.master.bind_all("<Motion>", self._on_activity)

    # UI creation -------------------------------------------------------------
    def _build_ui(self) -> None:
        header = ttk.Label(self, text="🔐 Password Vault", font=("Segoe UI", 18, "bold"))
        header.grid(row=0, column=0, sticky="w")
        stats_label = ttk.Label(self, textvariable=self.password_count_var, font=("Segoe UI", 10))
        stats_label.grid(row=1, column=0, sticky="w", pady=(4, 20))
        button_grid = ttk.Frame(self)
        button_grid.grid(row=2, column=0, sticky="nsew")
        button_grid.columnconfigure((0, 1), weight=1)
        make_primary_button(button_grid, "Add Password", self._open_add_dialog).grid(
            row=0, column=0, sticky="ew", padx=(0, 12), pady=(0, 12)
        )
        ttk.Button(button_grid, text="View Vault", command=self._open_vault).grid(
            row=0, column=1, sticky="ew", pady=(0, 12)
        )
        ttk.Button(button_grid, text="Generate Password", command=self._open_generator).grid(
            row=1, column=0, sticky="ew", pady=(0, 12)
        )
        ttk.Button(button_grid, text="Export Vault", command=self._export_vault).grid(
            row=1, column=1, sticky="ew", pady=(0, 12)
        )
        ttk.Button(button_grid, text="Import Vault", command=self._import_vault).grid(
            row=2, column=0, sticky="ew"
        )
        ttk.Button(button_grid, text="Change Vault Password", command=self._change_master_password).grid(
            row=2, column=1, sticky="ew"
        )

        controls_row = ttk.Frame(self)
        controls_row.grid(row=3, column=0, sticky="ew", pady=(20, 0))
        controls_row.columnconfigure(0, weight=1)

        ttk.Checkbutton(
            controls_row,
            text="Dark mode",
            variable=self.dark_mode_var,
            command=self._toggle_theme,
        ).grid(row=0, column=0, sticky="w")
        ttk.Button(controls_row, text="Lock Now", command=self.lock).grid(row=0, column=1, sticky="e")
        status_bar = ttk.Label(self, textvariable=self.status_var)
        status_bar.grid(row=4, column=0, sticky="ew", pady=(20, 0))
        for row_index in range(5):
            self.rowconfigure(row_index, weight=0)
        self.columnconfigure(0, weight=1)



    def _on_activity(self, _event) -> None:
        self.reset_inactivity_timer()



    def reset_inactivity_timer(self) -> None:
        if self._inactivity_job:
            self.after_cancel(self._inactivity_job)
        timeout_ms = self.Auto_lock_time* 60 * 1000
        self._inactivity_job = self.after(timeout_ms, self.lock)




#UI handlers
    def _open_add_dialog(self) -> None:
        self.reset_inactivity_timer()
        AddPasswordDialog(self.master, self.database, self.crypto, on_saved=self.refresh_stats)


    def _open_vault(self) -> None:
        self.reset_inactivity_timer()
        VaultViewer(self.master, self.database, self.crypto)



    def _open_generator(self) -> None:
        self.reset_inactivity_timer()
        GeneratorDialog(self.master)



    def _export_vault(self) -> None:
        records = self.database.fetch_passwords()
        if not records:
            messagebox.showinfo("Export", "No passwords to export yet.", parent=self.master)
            return
        save_path = filedialog.asksaveasfilename(
            title="Export encrypted vault",
            defaultextension=".json",
            filetypes=(("JSON", "*.json"), ("All files", "*.*")),
        )
        if not save_path:
            return
        payload = {
            "exported_at": datetime.utcnow().isoformat() + "Z",
            "records": [
                {
                    "site": record.site,
                    "username": record.username,
                    "password": base64.urlsafe_b64encode(record.password).decode("utf-8"),
                }
                for record in records
            ],
        }
        with open(save_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        self.status_var.set(f"Exported {len(records)} record(s) to {save_path}.")

    def _import_vault(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Import encrypted vault",
            filetypes=(("JSON", "*.json"), ("All files", "*.*")),
        )
        if not file_path:
            return
        try:
            with open(file_path, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
            imported = 0
            for record in payload.get("records", []):
                site = record.get("site")
                username = record.get("username")
                password_b64 = record.get("password")
                if not (site and username and password_b64):
                    continue
                encrypted = base64.urlsafe_b64decode(password_b64)
                self.database.add_password(site, username, encrypted)
                imported += 1
            self.refresh_stats()
            self.status_var.set(f"Imported {imported} credential(s) from file.")
        except (json.JSONDecodeError, OSError, ValueError) as exc:
            messagebox.showerror("Import failed", str(exc), parent=self.master)

    def _change_master_password(self) -> None:
        dialog = ChangeMasterPasswordDialog(self.master, self.auth)
        if dialog.changed:
            messagebox.showinfo("Vault Password", "Vault password updated.", parent=self.master)



    def _toggle_theme(self) -> None:
        self.reset_inactivity_timer()
        if self.dark_mode_var.get():
            self.theme.apply_dark_theme()
        else:
            self.theme.apply_light_theme()




    def refresh_stats(self) -> None:
        count = self.database.count_passwords()
        self.password_count_var.set(f"Stored passwords: {count}")




    def lock(self) -> None:
        if self._inactivity_job:
            self.after_cancel(self._inactivity_job)
            self._inactivity_job = None
        self.status_var.set("Vault locked")
        if callable(self.on_lock):
            self.on_lock()

    def destroy(self) -> None:  # type: ignore[override]
        self.master.unbind_all("<Any-KeyPress>")
        self.master.unbind_all("<Motion>")
        if self._inactivity_job:
            self.after_cancel(self._inactivity_job)
        super().destroy()


class GeneratorDialog:
    def __init__(self, master: tk.Misc) -> None:
        self.window = tk.Toplevel(master)
        self.window.title("Generate Strong Password")
        center_window(self.window, 360, 320)
        self.window.transient(master)
        self.window.grab_set()
        self.options = PasswordOptions()
        self.password_var = tk.StringVar()
        self.length_var = tk.IntVar(value=self.options.length)
        self.upper_var = tk.BooleanVar(value=self.options.use_upper)
        self.lower_var = tk.BooleanVar(value=self.options.use_lower)
        self.digits_var = tk.BooleanVar(value=self.options.use_digits)
        self.symbols_var = tk.BooleanVar(value=self.options.use_symbols)
        self._build_ui()




    def _build_ui(self) -> None:
        container = ttk.Frame(self.window, padding=16)
        container.pack(fill="both", expand=True)
        ttk.Label(container, text="Length").grid(row=0, column=0, sticky="w")
        length_spin = ttk.Spinbox(container, from_=8, to=64, textvariable=self.length_var, width=5)
        length_spin.grid(row=0, column=1, sticky="w")
        ttk.Checkbutton(container, text="Include uppercase", variable=self.upper_var).grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(container, text="Include lowercase", variable=self.lower_var).grid(row=2, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(container, text="Include digits", variable=self.digits_var).grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(container, text="Include symbols", variable=self.symbols_var).grid(row=4, column=0, columnspan=2, sticky="w")
        make_primary_button(container, "Generate", self._handle_generate).grid(row=5, column=0, columnspan=2, pady=(10, 10), sticky="ew")
        ttk.Entry(container, textvariable=self.password_var, width=40).grid(row=6, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Button(container, text="Copy", command=self._copy_to_clipboard).grid(row=7, column=0, columnspan=2, sticky="ew")
        for index in range(8):
            container.rowconfigure(index, pad=4)
        container.columnconfigure(0, weight=1)
        container.columnconfigure(1, weight=1)



    def _handle_generate(self) -> None:
        try:
            self.options.length = int(self.length_var.get())
            self.options.use_upper = bool(self.upper_var.get())
            self.options.use_lower = bool(self.lower_var.get())
            self.options.use_digits = bool(self.digits_var.get())
            self.options.use_symbols = bool(self.symbols_var.get())
            password = generate_password(self.options)
            self.password_var.set(password)
        except ValueError as exc:
            messagebox.showerror("Generator", str(exc), parent=self.window)



    def _copy_to_clipboard(self) -> None:
        password = self.password_var.get()
        if not password:
            messagebox.showinfo("Generator", "Generate a password first.", parent=self.window)
            return
        self.window.clipboard_clear()
        self.window.clipboard_append(password)
        messagebox.showinfo("Generator", "Password copied to clipboard!", parent=self.window)




class ChangeMasterPasswordDialog:
    def __init__(self, master: tk.Misc, auth_manager: AuthManager) -> None:
        self.auth = auth_manager
        self.changed = False
        self.window = tk.Toplevel(master)
        self.window.title("Change Vault Password")
        center_window(self.window, 420, 260)
        self.window.transient(master)
        self.window.grab_set()
        self.current_var = tk.StringVar()
        self.new_var = tk.StringVar()
        self.confirm_var = tk.StringVar()
        self._build_ui()



    def _build_ui(self) -> None:
        container = ttk.Frame(self.window, padding=20)
        container.pack(fill="both", expand=True)
        ttk.Label(container, text="Current password").grid(row=0, column=0, sticky="w")
        ttk.Entry(container, textvariable=self.current_var, show="*").grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(container, text="New password").grid(row=2, column=0, sticky="w")
        ttk.Entry(container, textvariable=self.new_var, show="*").grid(row=3, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(container, text="Confirm new password").grid(row=4, column=0, sticky="w")
        ttk.Entry(container, textvariable=self.confirm_var, show="*").grid(row=5, column=0, sticky="ew", pady=(0, 8))
        action_row = ttk.Frame(container)
        action_row.grid(row=6, column=0, sticky="ew", pady=(10, 0))
        make_primary_button(action_row, "Update", self._handle_update).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(action_row, text="Cancel", command=self.window.destroy).grid(row=0, column=1, sticky="ew", padx=(6, 0))
        container.columnconfigure(0, weight=1)



    def _handle_update(self) -> None:
        try:
            self.auth.change_master_password(
                self.current_var.get(),
                self.new_var.get(),
                self.confirm_var.get(),
            )
        except ValueError as exc:
            messagebox.showerror("Vault Password", str(exc), parent=self.window)
            return
        self.changed = True
        self.window.destroy()
