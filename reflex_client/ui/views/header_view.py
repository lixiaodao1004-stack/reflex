from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from ...model import AppModel
from .. import theme


class HeaderView(tk.Frame):
    """Top bar: navigation, connection state, upload queue, account."""

    def __init__(self, master, model: AppModel):
        super().__init__(master, background=theme.CARD, highlightbackground=theme.BORDER, highlightthickness=1)
        self.on_home: Callable[[], None] = lambda: None
        self.on_history: Callable[[], None] = lambda: None
        self.on_sync: Callable[[], None] = lambda: None
        self.on_logout: Callable[[], None] = lambda: None
        self.on_relogin: Callable[[], None] = lambda: None

        inner = ttk.Frame(self, style="Card.TFrame", padding=(16, 8))
        inner.pack(fill="x")
        tk.Label(inner, text="⚡ Reflex", bg=theme.CARD, fg=theme.ACCENT,
                 font=theme.font(15, "bold")).pack(side="left")
        ttk.Button(inner, text="Home", style="Small.TButton", command=lambda: self.on_home()).pack(side="left", padx=(18, 4))
        ttk.Button(inner, text="History", style="Small.TButton", command=lambda: self.on_history()).pack(side="left", padx=4)

        ttk.Button(inner, text="Log out", style="Small.TButton", command=lambda: self.on_logout()).pack(side="right")
        self.user_lbl = ttk.Label(inner, style="Card.TLabel", font=theme.font(10, "bold"))
        self.user_lbl.pack(side="right", padx=(12, 10))
        self.sync_btn = ttk.Button(inner, text="Sync now", style="Small.TButton", command=lambda: self.on_sync())
        self.sync_btn.pack(side="right", padx=4)
        self.pending_lbl = ttk.Label(inner, style="CardMuted.TLabel")
        self.pending_lbl.pack(side="right", padx=4)
        self.relogin_btn = ttk.Button(inner, text="Log in to upload", style="Small.TButton", command=lambda: self.on_relogin())
        self.conn_lbl = tk.Label(inner, bg=theme.CARD, font=theme.font(10, "bold"))
        self.conn_lbl.pack(side="right", padx=10)

        model.username.subscribe(lambda u: self.user_lbl.configure(text=u or ""))
        model.online.subscribe(self._set_online)
        model.pending_count.subscribe(self._set_pending)
        model.needs_login.subscribe(self._set_needs_login)

    def _set_online(self, online: bool) -> None:
        self.conn_lbl.configure(text="● Online" if online else "● Offline",
                                fg=theme.SUCCESS if online else theme.WARNING)

    def _set_pending(self, n: int) -> None:
        self.pending_lbl.configure(text=f"{n} waiting to upload" if n else "All results synced")
        self.sync_btn.state(["!disabled"] if n else ["disabled"])

    def _set_needs_login(self, needed: bool) -> None:
        if needed:
            self.relogin_btn.pack(side="right", padx=4, before=self.conn_lbl)
        else:
            self.relogin_btn.pack_forget()
