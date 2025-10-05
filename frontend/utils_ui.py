from __future__ import annotations
import tkinter as tk
from tkinter import ttk




_PRIMARY_BG = "#1e1e1e"
_PRIMARY_FG = "#f0f0f0"
_LIGHT_BG = "#f9fafc"
_LIGHT_FG = "#1c1c1c"
_ACCENT = "#2a5298"





def center_window(window: tk.Tk | tk.Toplevel, width: int = 400, height: int = 300) -> None:
    window.update_idletasks()
    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()
    x = (screen_width // 2) - (width // 2)
    y = (screen_height // 2) - (height // 2)
    window.geometry(f"{width}x{height}+{x}+{y}")




class ThemeManager:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.style = ttk.Style(root)
        self._dark_mode = False
        self.apply_light_theme()
    @property
    def dark_mode(self) -> bool:
        return self._dark_mode



    def toggle(self) -> None:
        if self._dark_mode:
            self.apply_light_theme()
        else:
            self.apply_dark_theme()



    def apply_light_theme(self) -> None:
        self._dark_mode = False
        self._configure_styles(
            background=_LIGHT_BG,
            foreground=_LIGHT_FG,
            accent=_ACCENT,
            button_bg="#ffffff",
            button_fg=_LIGHT_FG,
            entry_bg="#ffffff",
        )



    def apply_dark_theme(self) -> None:
        self._dark_mode = True
        self._configure_styles(
            background=_PRIMARY_BG,
            foreground=_PRIMARY_FG,
            accent="#4c8bf5",
            button_bg="#2a2a2a",
            button_fg=_PRIMARY_FG,
            entry_bg="#2d2d30",
        )




    def _configure_styles(
        self,
        *,
        background: str,
        foreground: str,
        accent: str,
        button_bg: str,
        button_fg: str,
        entry_bg: str,
    ) -> None:
        self.root.configure(bg=background)
        self.style.configure("TLabel", background=background, foreground=foreground)
        self.style.configure("TFrame", background=background)
        self.style.configure(
            "TButton",
            background=button_bg,
            foreground=button_fg,
            padding=(8, 4),
        )
        self.style.map(
            "TButton",
            background=[("active", accent)],
            foreground=[("active", "#ffffff")],
        )
        self.style.configure(
            "Accent.TButton",
            background=accent,
            foreground="#ffffff",
            padding=(8, 6),
        )
        self.style.map(
            "Accent.TButton",
            background=[("active", accent)],
            foreground=[("active", "#ffffff")],
        )
        self.style.configure("TEntry", fieldbackground=entry_bg, foreground=foreground)
        self.style.configure("Treeview", background=entry_bg, fieldbackground=entry_bg, foreground=foreground)
        self.style.configure(
            "Treeview.Heading",
            background=accent,
            foreground="#ffffff",
        )




def make_primary_button(parent: tk.Widget, text: str, command) -> ttk.Button:
    return ttk.Button(parent, text=text, command=command, style="Accent.TButton")
