from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from .. import theme
from ..widgets.common import Card


class InstructionsView(ttk.Frame):
    """Shows the task's instructions and key map; start practice or skip it."""

    def __init__(self, master):
        super().__init__(master, padding=(28, 22))
        self.on_back: Callable[[], None] = lambda: None
        self.on_practice: Callable[[], None] = lambda: None
        self.on_skip_practice: Callable[[], None] = lambda: None

        self.title = ttk.Label(self, text="", style="Title.TLabel")
        self.title.pack(anchor="w")
        self.subtitle = ttk.Label(self, text="", style="Muted.TLabel")
        self.subtitle.pack(anchor="w", pady=(2, 16))

        card = Card(self, padding=22)
        card.pack(fill="x")
        ttk.Label(card.body, text="How it works", style="CardH2.TLabel").pack(anchor="w")
        self.text = ttk.Label(card.body, text="", style="Card.TLabel", font=theme.font(12), justify="left")
        self.text.pack(anchor="w", pady=(8, 14))
        ttk.Label(card.body, text="Keys", style="CardH2.TLabel").pack(anchor="w")
        self.keys = ttk.Frame(card.body, style="Card.TFrame")
        self.keys.pack(anchor="w", pady=(8, 10))
        ttk.Label(card.body, text="Press Esc at any time to quit; a quit session is not saved. "
                                  "Results are kept on this computer until the server confirms them.",
                  style="CardMuted.TLabel", font=theme.font(9), wraplength=760).pack(anchor="w")

        nav = ttk.Frame(self)
        nav.pack(fill="x", pady=(18, 0))
        ttk.Button(nav, text="← Back", command=lambda: self.on_back()).pack(side="left")
        self.practice_btn = ttk.Button(nav, text="Start practice", style="Accent.TButton",
                                       command=lambda: self.on_practice())
        self.practice_btn.pack(side="right")
        ttk.Button(nav, text="Skip practice", command=lambda: self.on_skip_practice()).pack(side="right", padx=8)

    def show(self, title: str, subtitle: str, text: str, legend: list[tuple[str, str]], practice_trials: int) -> None:
        self.title.configure(text=title)
        self.subtitle.configure(text=subtitle)
        self.text.configure(text=text)
        for w in self.keys.winfo_children():
            w.destroy()
        for key, meaning in legend:
            row = ttk.Frame(self.keys, style="Card.TFrame")
            row.pack(anchor="w", pady=2)
            tk.Label(row, text=f" {key} ", bg="#EEF1F6", fg=theme.TEXT, font=theme.font(11, "bold"),
                     relief="flat", padx=6, pady=2).pack(side="left")
            ttk.Label(row, text=f"  {meaning}", style="Card.TLabel").pack(side="left")
        self.practice_btn.configure(text=f"Start practice ({practice_trials} trials)")
