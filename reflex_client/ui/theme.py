"""Colours, fonts and ttk styles."""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

BG = "#F4F5F7"
CARD = "#FFFFFF"
BORDER = "#DADDE3"
TEXT = "#1F2328"
MUTED = "#667085"
ACCENT = "#2457D6"
ACCENT_DARK = "#1A43A8"
SUCCESS = "#178A45"
WARNING = "#B46A00"
DANGER = "#C62828"
STAGE = "#15171C"          # stimulus canvas background
STAGE_TEXT = "#9AA0AA"

OUTCOME_COLORS = {
    "HIT": "#2E9E4F",
    "CORRECT_REJECTION": "#5DA9E9",
    "WRONG_KEY": "#C62828",
    "FALSE_ALARM": "#E67E22",
    "MISS": "#7F8C8D",
    "ANTICIPATION": "#8E44AD",
}
OUTCOME_LABELS = {
    "HIT": "Correct",
    "CORRECT_REJECTION": "Correct (withheld)",
    "WRONG_KEY": "Wrong key",
    "FALSE_ALARM": "False alarm",
    "MISS": "Miss / timeout",
    "ANTICIPATION": "Anticipation",
}

FAMILY = "Segoe UI" if sys.platform.startswith("win") else ("Helvetica Neue" if sys.platform == "darwin" else "DejaVu Sans")


def font(size: int = 11, weight: str = "normal") -> tuple:
    return (FAMILY, size, weight)


def apply(root: tk.Tk) -> None:
    try:  # sharper text on high-DPI Windows screens
        if sys.platform.startswith("win"):
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root.configure(bg=BG)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        try:
            tkfont.nametofont(name).configure(family=FAMILY, size=11)
        except tk.TclError:
            pass

    s = ttk.Style(root)
    try:
        s.theme_use("clam")
    except tk.TclError:
        pass
    s.configure(".", background=BG, foreground=TEXT, font=font(11))
    s.configure("TFrame", background=BG)
    s.configure("Card.TFrame", background=CARD)
    s.configure("TLabel", background=BG, foreground=TEXT)
    s.configure("Card.TLabel", background=CARD)
    s.configure("Title.TLabel", font=font(22, "bold"))
    s.configure("H2.TLabel", font=font(15, "bold"))
    s.configure("CardH2.TLabel", font=font(14, "bold"), background=CARD)
    s.configure("Muted.TLabel", foreground=MUTED)
    s.configure("CardMuted.TLabel", foreground=MUTED, background=CARD)
    s.configure("Error.TLabel", foreground=DANGER)
    s.configure("Metric.TLabel", font=font(22, "bold"), background=CARD)
    s.configure("TButton", padding=(14, 7), font=font(11))
    s.configure("Small.TButton", padding=(10, 4), font=font(10))
    s.configure("Accent.TButton", background=ACCENT, foreground="white", bordercolor=ACCENT,
                focuscolor=ACCENT, padding=(16, 8), font=font(11, "bold"))
    s.map("Accent.TButton",
          background=[("disabled", "#9DB2E8"), ("pressed", ACCENT_DARK), ("active", ACCENT_DARK)],
          foreground=[("disabled", "#EEF2FB")])
    s.configure("Link.TButton", background=BG, foreground=ACCENT, borderwidth=0, padding=(4, 2))
    s.map("Link.TButton", background=[("active", BG)], foreground=[("active", ACCENT_DARK)])
    s.configure("TRadiobutton", background=CARD)
    s.configure("TCheckbutton", background=CARD)
    s.configure("Bg.TRadiobutton", background=BG)
    s.configure("Treeview", rowheight=26, font=font(10), fieldbackground=CARD, background=CARD)
    s.configure("Treeview.Heading", font=font(10, "bold"))
    s.configure("TNotebook", background=BG)
    s.configure("TNotebook.Tab", padding=(14, 6))
    s.configure("Horizontal.TProgressbar", troughcolor="#2A2D35", background=ACCENT, thickness=6)
