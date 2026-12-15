"""Reusable widgets: card frame, metric tile, status pill, table."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .. import theme


class Card(tk.Frame):
    def __init__(self, master, padding: int = 16, **kw):
        super().__init__(master, background=theme.CARD, highlightbackground=theme.BORDER,
                         highlightthickness=1, bd=0, **kw)
        self.body = ttk.Frame(self, style="Card.TFrame", padding=padding)
        self.body.pack(fill="both", expand=True)


class MetricTile(Card):
    def __init__(self, master, label: str, **kw):
        super().__init__(master, padding=12, **kw)
        ttk.Label(self.body, text=label, style="CardMuted.TLabel").pack(anchor="w")
        self.value = ttk.Label(self.body, text="-", style="Metric.TLabel")
        self.value.pack(anchor="w", pady=(2, 0))
        self.sub = ttk.Label(self.body, text="", style="CardMuted.TLabel", font=theme.font(9))
        self.sub.pack(anchor="w")

    def set(self, value: str, sub: str = "") -> None:
        self.value.configure(text=value)
        self.sub.configure(text=sub)


class StatusPill(tk.Label):
    COLORS = {
        "saved": ("#E7F6EC", theme.SUCCESS),
        "uploading": ("#E8EEFC", theme.ACCENT),
        "waiting": ("#FFF4E0", theme.WARNING),
        "local": ("#EEF0F3", theme.MUTED),
        "rejected": ("#FDECEC", theme.DANGER),
        "auth": ("#FFF4E0", theme.WARNING),
        "idle": ("#EEF0F3", theme.MUTED),
    }
    ICONS = {"saved": "✓", "uploading": "↻", "waiting": "⏸", "local": "•",
             "rejected": "✕", "auth": "!", "idle": "•"}

    def __init__(self, master, **kw):
        super().__init__(master, padx=10, pady=4, font=theme.font(10, "bold"), **kw)
        self.set("idle", "")

    def set(self, kind: str, text: str) -> None:
        bg, fg = self.COLORS.get(kind, self.COLORS["idle"])
        icon = self.ICONS.get(kind, "")
        self.configure(text=f"{icon}  {text}" if text else "", bg=bg, fg=fg)


def make_table(master, columns: list[tuple[str, str, int, str]], height: int = 10,
               selectmode: str = "browse") -> ttk.Treeview:
    """columns: (id, heading, width, anchor). Returns the Treeview (packed in a frame with a scrollbar)."""
    frame = ttk.Frame(master)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings", height=height,
                        selectmode=selectmode)
    for cid, heading, width, anchor in columns:
        tree.heading(cid, text=heading, anchor=anchor)
        tree.column(cid, width=width, anchor=anchor, stretch=True)
    sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    tree.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    tree.frame = frame  # type: ignore[attr-defined]
    tree.tag_configure("error", background="#FFF6F0")
    return tree


def fmt_ms(v) -> str:
    return "-" if v is None else f"{v:.0f} ms"


def fmt_pct(v) -> str:
    return "-" if v is None else f"{v * 100:.1f}%"
