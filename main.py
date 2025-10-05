from __future__ import annotations
import base64
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional
import kivy


kivy.require("2.3.0")



from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.properties import BooleanProperty, ListProperty, NumericProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen, ScreenManager
from backend.auth import AuthManager
from backend.crypto import CryptoManager
from backend.db import Database, PasswordRecord, SecretRecord
from backend.password_gen import PasswordOptions, generate_password




Window.clearcolor = (0.11, 0.12, 0.15, 1)
Window.size = (1280, 820)
# Use the app icon from the assets folder for the Kivy window/taskbar.
# Prefer the provided favicon .ico (assets/favicon (1).ico). Keep a PNG fallback.
try:
    # Preference: use the ICO that you provided so the window/taskbar shows the intended icon
    Window.set_icon(r'assets\favicon (1).ico')
except Exception:
    try:
        Window.set_icon('assets/search.png')
    except Exception:
        # If the assets aren't available at runtime (e.g. during some build steps), ignore safely
        pass


class LoginScreen(Screen):
    show_confirm = BooleanProperty(False)
    primary_button_text = StringProperty("Unlock Vault")
    toggle_button_text = StringProperty("Create a new account")
    status_message = StringProperty("")

    def on_pre_enter(self) -> None:
        self.status_message = ""
        password_input = self.ids.get("password_input")
        if password_input is not None:
            password_input.text = ""
        confirm_input = self.ids.get("confirm_input")
        if confirm_input is not None:
            confirm_input.text = ""
        name_input = self.ids.get("name_input")
        if name_input is not None:
            name_input.text = ""
        self.sync_with_master_state()

    def sync_with_master_state(self) -> None:
        app = App.get_running_app()
        if app.auth.is_master_password_set():
            self.set_mode("login")
        else:
            self.set_mode("setup")

    def toggle_mode(self) -> None:
        self.set_mode("setup" if not self.show_confirm else "login")

    def set_mode(self, mode: str) -> None:
        self.show_confirm = mode == "setup"
        if self.show_confirm:
            self.primary_button_text = "Create Account"
            self.toggle_button_text = "Back to sign in"
        else:
            self.primary_button_text = "Unlock Vault"
            self.toggle_button_text = "Create a new account"
            confirm_input = self.ids.get("confirm_input")
            if confirm_input is not None:
                confirm_input.text = ""
            name_input = self.ids.get("name_input")
            if name_input is not None:
                name_input.text = ""

    def submit(self, password: str, confirm: str, name: str) -> None:
        app = App.get_running_app()
        success, message = app.handle_login(
            password,
            confirm,
            name,
            creating=self.show_confirm,
        )
        if success:
            self.status_message = ""
            password_input = self.ids.get("password_input")
            if password_input is not None:
                password_input.text = ""
            confirm_input = self.ids.get("confirm_input")
            if confirm_input is not None:
                confirm_input.text = ""
            name_input = self.ids.get("name_input")
            if name_input is not None:
                name_input.text = ""
        else:
            self.status_message = message


class DashboardScreen(Screen):
    def on_pre_enter(self) -> None:
        App.get_running_app().refresh_dashboard()
        App.get_running_app().reset_inactivity_timer()

    def on_search(self, query: str) -> None:
        App.get_running_app().refresh_dashboard(query)


class VaultRow(BoxLayout):
    record_id = NumericProperty(0)
    site = StringProperty("")
    username = StringProperty("")

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.orientation = "vertical"


class SecretRow(BoxLayout):
    record_id = NumericProperty(0)
    title = StringProperty("")
    preview = StringProperty("")

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.orientation = "vertical"


class AddCredentialPopup(Popup):
    status_message = StringProperty("")

    def open_generator(self, password_input) -> None:
        def apply_password(value: str) -> None:
            password_input.text = value
            self.status_message = "Generated password inserted."

        App.get_running_app().open_generator_popup(on_apply=apply_password)

    def save(self, site: str, username: str, password: str) -> None:
        success, message = App.get_running_app().add_credential(site, username, password)
        if success:
            self.dismiss()
        else:
            self.status_message = message


class AddSecretPopup(Popup):
    status_message = StringProperty("")

    def save(self, title: str, content: str) -> None:
        success, message = App.get_running_app().add_secret(title, content)
        if success:
            self.dismiss()
        else:
            self.status_message = message


class ViewSecretPopup(Popup):
    secret_title = StringProperty("")
    secret_content = StringProperty("")

    def copy_content(self) -> None:
        Clipboard.copy(self.secret_content)


class SettingsPopup(Popup):
    display_name = StringProperty("")
    auto_lock_minutes = NumericProperty(5)

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        app = App.get_running_app()
        self.display_name = app.display_name or "Vault owner"


class ChangeMasterPopup(Popup):
    status_message = StringProperty("")

    def update_master(self, current: str, new: str, confirm: str) -> None:
        success, message = App.get_running_app().change_master_password(current, new, confirm)
        if success:
            self.dismiss()
        else:
            self.status_message = message


class ViewCredentialPopup(Popup):
    site = StringProperty("")
    username = StringProperty("")
    password = StringProperty("")
    is_revealed = BooleanProperty(False)

    def toggle_password_visibility(self, text_input) -> None:
        self.is_revealed = not self.is_revealed
        text_input.password = not self.is_revealed


class GeneratorPopup(Popup):
    length = NumericProperty(16)
    use_upper = BooleanProperty(True)
    use_lower = BooleanProperty(True)
    use_digits = BooleanProperty(True)
    use_symbols = BooleanProperty(True)
    generated = StringProperty("")
    status_message = StringProperty("")

    def __init__(self, on_apply: Optional[Callable[[str], None]] = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self._on_apply = on_apply

    def on_open(self) -> None:
        self.generate()

    def update_length_from_text(self, value: str) -> None:
        if value is None:
            return
        cleaned = value.strip()
        if not cleaned:
            self.status_message = ""
            if "length_input" in self.ids:
                desired_text = str(self.length)
                if self.ids.length_input.text != desired_text:
                    self.ids.length_input.text = desired_text
            return
        try:
            parsed = max(8, int(cleaned))
        except ValueError:
            self.status_message = "Length must be a number"
            return
        if self.length != parsed:
            self.length = parsed
        self.status_message = ""

    def on_length(self, _instance, value) -> None:
        try:
            display_value = str(int(value))
        except (TypeError, ValueError):
            display_value = str(self.length)
        if "length_input" in self.ids:
            if self.ids.length_input.text != display_value:
                self.ids.length_input.text = display_value

    def set_flag(self, flag: str, active: bool) -> None:
        setattr(self, flag, active)

    def generate(self) -> None:
        try:
            options = PasswordOptions(
                length=int(self.length),
                use_upper=self.use_upper,
                use_lower=self.use_lower,
                use_digits=self.use_digits,
                use_symbols=self.use_symbols,
            )
            password = generate_password(options)
        except ValueError as exc:
            self.generated = ""
            self.status_message = str(exc)
            return

        self.generated = password
        self.status_message = ""

    def use(self) -> None:
        if not self.generated:
            self.status_message = "Generate a password first"
            return
        if self._on_apply:
            self._on_apply(self.generated)
        App.get_running_app().copy_to_clipboard(self.generated)
        self.dismiss()


class FilePathPopup(Popup):
    popup_title = StringProperty("Select Path")
    description = StringProperty("")
    initial_dir = StringProperty(str(Path.home()))
    filters = ListProperty(["*"])
    dirselect = BooleanProperty(False)
    path_text = StringProperty("")
    status_message = StringProperty("")
    default_filename = StringProperty("vault_export.json")

    def __init__(self, callback: Callable[[Path], None], **kwargs) -> None:
        super().__init__(**kwargs)
        self._callback = callback
        if not self.path_text:
            self.path_text = str(Path(self.initial_dir) / self.default_filename)

    def update_selection(self, selection) -> None:
        if not selection:
            return
        selected = Path(selection[0])
        if self.dirselect and selected.is_dir():
            candidate = selected / self.default_filename
        else:
            candidate = selected
        self.path_text = str(candidate)
        if "path_input" in self.ids:
            self.ids.path_input.text = self.path_text

    def confirm(self, raw_path: str) -> None:
        path = Path(raw_path).expanduser()
        if self.dirselect and path.is_dir():
            path = path / self.default_filename
        if self.dirselect and not path.parent.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._callback(path)
            self.dismiss()
        except ValueError as exc:
            self.status_message = str(exc)


class PasswordManagerApp(App):
    status_message = StringProperty("")
    dashboard_subtitle = StringProperty("Manage your credentials securely.")
    display_name = StringProperty("")

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.db = Database()
        self.crypto = CryptoManager()
        self.auth = AuthManager(self.db)
        self._current_records: list[PasswordRecord] = []
        self._current_secrets: list[SecretRecord] = []
        self._inactivity_event = None
        self.display_name = self.auth.get_display_name() or ""
        self._update_dashboard_subtitle()
        Window.bind(on_touch_down=self._on_user_activity, on_key_down=self._on_user_activity)

    def build(self):
        self.screen_manager = ScreenManager()
        self.login_screen = LoginScreen(name="login")
        self.dashboard_screen = DashboardScreen(name="dashboard")
        self.screen_manager.add_widget(self.login_screen)
        self.screen_manager.add_widget(self.dashboard_screen)
        return self.screen_manager

    def on_start(self) -> None:
        self.login_screen.sync_with_master_state()

    @property
    def data_dir(self) -> Path:
        return Path(__file__).resolve().parent

    def _update_dashboard_subtitle(self) -> None:
        if self.display_name:
            self.dashboard_subtitle = f"Welcome back, {self.display_name}. Manage your credentials securely."
        else:
            self.dashboard_subtitle = "Manage your credentials securely."

    def handle_login(
        self,
        password: str,
        confirm: str,
        display_name: str,
        *,
        creating: bool,
    ) -> tuple[bool, str]:
        password = password.strip()
        confirm = confirm.strip()
        name_value = display_name.strip()
        if not password:
            return False, "Enter your vault password."

        if creating:
            try:
                self.auth.set_master_password(password, confirm, display_name=name_value)
            except ValueError as exc:
                return False, str(exc)
            self.status_message = "Vault unlocked."
            self.display_name = self.auth.get_display_name() or ""
            self._update_dashboard_subtitle()
            self.show_dashboard()
            return True, ""

        if self.auth.verify_master_password(password):
            self.status_message = "Vault unlocked."
            self.display_name = self.auth.get_display_name() or ""
            self._update_dashboard_subtitle()
            self.show_dashboard()
            return True, ""
        return False, "Incorrect password."

    def show_dashboard(self) -> None:
        self.screen_manager.current = "dashboard"
        self.refresh_dashboard()
        self.reset_inactivity_timer()

    def refresh_dashboard(self, search: str | None = None) -> None:
        text = (search or "").strip()
        query = text or None

        records = self.db.fetch_passwords(query)
        self._current_records = records

        secrets = self.db.fetch_secrets(query)
        self._current_secrets = secrets

        if "count_label" in self.dashboard_screen.ids:
            self.dashboard_screen.ids.count_label.text = (
                f"Credentials: {len(records)} | Secrets: {len(secrets)}"
            )

        grid = self.dashboard_screen.ids.vault_grid
        grid.clear_widgets()
        if not records:
            placeholder = Label(
                text="No credentials stored yet. Add your first entry!",
                size_hint_y=None,
                height=60,
                color=(1, 1, 1, 0.75),
                halign="center",
                valign="middle",
            )
            placeholder.size_hint_x = 1
            placeholder.bind(width=lambda inst, value: setattr(inst, "text_size", (value * 0.95, None)))
            grid.add_widget(placeholder)
        else:
            for record in records:
                row = VaultRow()
                row.record_id = record.id
                row.site = record.site
                row.username = record.username
                grid.add_widget(row)

        secret_grid = self.dashboard_screen.ids.secret_grid
        secret_grid.clear_widgets()
        if not secrets:
            placeholder = Label(
                text="No XLink secrets yet. Save your first note!",
                size_hint_y=None,
                height=60,
                color=(1, 1, 1, 0.75),
                halign="center",
                valign="middle",
            )
            placeholder.size_hint_x = 1
            placeholder.bind(width=lambda inst, value: setattr(inst, "text_size", (value * 0.95, None)))
            secret_grid.add_widget(placeholder)
        else:
            for record in secrets:
                row = SecretRow()
                row.record_id = record.id
                row.title = record.title
                row.preview = ""
                secret_grid.add_widget(row)

    def add_credential(self, site: str, username: str, password: str) -> tuple[bool, str]:
        site = site.strip()
        username = username.strip()
        if not site or not username or not password:
            return False, "Fill in all fields."
        encrypted = self.crypto.encrypt(password)
        self.db.add_password(site, username, encrypted)
        self.status_message = f"Credential saved for {site}."
        self.refresh_dashboard()
        self.reset_inactivity_timer()
        return True, ""

    def add_secret(self, title: str, content: str) -> tuple[bool, str]:
        title = title.strip()
        content = content.strip()
        if not title or not content:
            return False, "Provide a title and secret."
        encrypted = self.crypto.encrypt(content)
        self.db.add_secret(title, encrypted)
        self.status_message = f"Secret saved to XLink as '{title}'."
        self.refresh_dashboard()
        self.reset_inactivity_timer()
        return True, ""

    def get_record(self, record_id: int) -> Optional[PasswordRecord]:
        for record in self._current_records:
            if record.id == record_id:
                return record
        return None

    def get_secret_record(self, record_id: int) -> Optional[SecretRecord]:
        for record in self._current_secrets:
            if record.id == record_id:
                return record
        return None

    def copy_username(self, record_id: int) -> None:
        record = self.get_record(record_id)
        if not record:
            self.status_message = "Unable to find record."
            return
        self.copy_to_clipboard(record.username)

    def copy_password(self, record_id: int) -> None:
        record = self.get_record(record_id)
        if not record:
            self.status_message = "Unable to find record."
            return
        try:
            password = self.crypto.decrypt(record.password)
        except ValueError as exc:
            self.status_message = str(exc)
            return
        self.copy_to_clipboard(password)

    def delete_credential(self, record_id: int) -> None:
        record = self.get_record(record_id)
        if not record:
            self.status_message = "Record already removed."
            return
        self.db.delete_password(record_id)
        self.status_message = f"Deleted credential for {record.site}."
        self.refresh_dashboard()
        self.reset_inactivity_timer()

    def delete_secret(self, record_id: int) -> None:
        record = self.get_secret_record(record_id)
        if not record:
            self.status_message = "Secret already removed."
            return
        self.db.delete_secret(record_id)
        self.status_message = f"Deleted XLink secret '{record.title}'."
        self.refresh_dashboard()
        self.reset_inactivity_timer()

    def copy_to_clipboard(self, value: str) -> None:
        if not value:
            self.status_message = "Nothing to copy."
            return
        Clipboard.copy(value)
        self.status_message = "Copied to clipboard."
        self.reset_inactivity_timer()

    def open_add_popup(self) -> None:
        self.reset_inactivity_timer()
        AddCredentialPopup().open()

    def open_add_secret_popup(self) -> None:
        self.reset_inactivity_timer()
        AddSecretPopup().open()

    def open_change_master_popup(self) -> None:
        self.reset_inactivity_timer()
        ChangeMasterPopup().open()

    def open_settings_popup(self) -> None:
        self.reset_inactivity_timer()
        SettingsPopup().open()

    def open_view_popup(self, record_id: int) -> None:
        self.reset_inactivity_timer()
        record = self.get_record(record_id)
        if not record:
            self.status_message = "Unable to find record."
            return
        try:
            password = self.crypto.decrypt(record.password)
        except ValueError as exc:
            self.status_message = str(exc)
            return
        popup = ViewCredentialPopup()
        popup.site = record.site
        popup.username = record.username
        popup.password = password
        popup.open()

    def open_view_secret_popup(self, record_id: int) -> None:
        self.reset_inactivity_timer()
        record = self.get_secret_record(record_id)
        if not record:
            self.status_message = "Unable to find secret."
            return
        try:
            content = self.crypto.decrypt(record.content)
        except ValueError as exc:
            self.status_message = str(exc)
            return
        popup = ViewSecretPopup()
        popup.title = record.title or "XLink Secret"
        popup.secret_title = record.title
        popup.secret_content = content
        popup.open()

    def open_generator_popup(self, on_apply: Optional[Callable[[str], None]] = None) -> None:
        self.reset_inactivity_timer()
        if on_apply is None:
            on_apply = self.copy_to_clipboard
        GeneratorPopup(on_apply=on_apply).open()

    def open_export_popup(self) -> None:
        self.reset_inactivity_timer()
        default_path = self.data_dir / "vault_export.json"
        popup = FilePathPopup(
            callback=self.export_vault,
            popup_title="Export Vault",
            description="Select a destination directory or type a filename (.json).",
            initial_dir=str(default_path.parent),
            dirselect=True,
            path_text=str(default_path),
            default_filename="vault_export.json",
            filters=['*.json'],
        )
        popup.open()

    def open_import_popup(self) -> None:
        self.reset_inactivity_timer()
        popup = FilePathPopup(
            callback=self.import_vault,
            popup_title="Import Encrypted Vault",
            description="Choose an exported JSON vault file to import.",
            initial_dir=str(self.data_dir),
            dirselect=False,
            path_text=str(self.data_dir / "vault_export.json"),
            default_filename="vault_export.json",
            filters=['*.json'],
        )
        popup.open()

    def export_vault(self, path: Path) -> None:
        if path.suffix.lower() != ".json":
            path = path.with_suffix(".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        records = self.db.fetch_passwords()
        payload = {
            "exported_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "records": [
                {
                    "site": record.site,
                    "username": record.username,
                    "password": base64.urlsafe_b64encode(record.password).decode("utf-8"),
                }
                for record in records
            ],
        }
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        self.status_message = f"Exported {len(records)} credential(s) to {path.name}."

    def import_vault(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            raise ValueError("Select an existing JSON file.")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON file: {exc}") from exc

        imported = 0
        for record in payload.get("records", []):
            site = record.get("site")
            username = record.get("username")
            password_b64 = record.get("password")
            if not (site and username and password_b64):
                continue
            try:
                encrypted = base64.urlsafe_b64decode(password_b64)
            except (ValueError, TypeError):
                continue
            self.db.add_password(site, username, encrypted)
            imported += 1

        self.status_message = f"Imported {imported} credential(s) from {path.name}."
        self.refresh_dashboard()

    def change_master_password(self, current: str, new: str, confirm: str) -> tuple[bool, str]:
        try:
            self.auth.change_master_password(current, new, confirm)
        except ValueError as exc:
            return False, str(exc)
        self.status_message = "Vault password updated."
        self.reset_inactivity_timer()
        return True, ""

    def lock(self) -> None:
        self.screen_manager.current = "login"
        self.login_screen.sync_with_master_state()
        self.login_screen.status_message = "Vault locked."
        self.status_message = "Vault locked."
        if self._inactivity_event:
            self._inactivity_event.cancel()
            self._inactivity_event = None

    def reset_inactivity_timer(self) -> None:
        if self.screen_manager.current != "dashboard":
            return
        if self._inactivity_event is not None:
            self._inactivity_event.cancel()
        self._inactivity_event = Clock.schedule_once(self._lock_due_to_inactivity, 5 * 60)

    def _lock_due_to_inactivity(self, *_args) -> None:
        self.status_message = "Session locked after inactivity."
        self.lock()

    def _on_user_activity(self, *_args) -> None:
        if self.screen_manager.current == "dashboard":
            self.reset_inactivity_timer()


def main() -> None:
    PasswordManagerApp().run()


if __name__ == "__main__":
    main()
