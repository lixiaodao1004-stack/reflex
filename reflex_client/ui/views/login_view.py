from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from .. import theme
from ..widgets.common import Card


class LoginView(ttk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.on_login: Callable[[str, str, str, bool], None] = lambda *a: None
        self.on_register: Callable[[str, str, str, str, bool], None] = lambda *a: None
        self.on_offline: Callable[[], None] = lambda: None
        self._register_mode = False

        wrap = ttk.Frame(self)
        wrap.place(relx=0.5, rely=0.47, anchor="center")
        tk.Label(wrap, text="⚡ Reflex", bg=theme.BG, fg=theme.ACCENT, font=theme.font(30, "bold")).pack()
        ttk.Label(wrap, text="Reaction-time training", style="Muted.TLabel").pack(pady=(0, 18))

        card = Card(wrap, padding=24)
        card.pack()
        b = card.body
        self.mode_lbl = ttk.Label(b, text="Log in", style="CardH2.TLabel")
        self.mode_lbl.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        self.server = tk.StringVar()
        self.username = tk.StringVar()
        self.password = tk.StringVar()
        self.email = tk.StringVar()
        self.remember = tk.BooleanVar(value=True)

        def row(r, label, var, show=None):
            ttk.Label(b, text=label, style="Card.TLabel").grid(row=r, column=0, sticky="w", pady=4, padx=(0, 12))
            e = ttk.Entry(b, textvariable=var, width=34, show=show or "")
            e.grid(row=r, column=1, sticky="ew", pady=4)
            return e

        row(1, "Server", self.server)
        self.user_entry = row(2, "Username", self.username)
        self.pw_entry = row(3, "Password", self.password, show="•")
        self.email_lbl = ttk.Label(b, text="Email (optional)", style="Card.TLabel")
        self.email_entry = ttk.Entry(b, textvariable=self.email, width=34)

        ttk.Checkbutton(b, text="Remember me on this computer", variable=self.remember).grid(
            row=5, column=1, sticky="w", pady=(6, 0))
        self.error = ttk.Label(b, text="", style="Error.TLabel", background=theme.CARD, wraplength=340)
        self.error.grid(row=6, column=0, columnspan=2, sticky="w", pady=(8, 0))

        btns = ttk.Frame(b, style="Card.TFrame")
        btns.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        self.submit = ttk.Button(btns, text="Log in", style="Accent.TButton", command=self._submit)
        self.submit.pack(side="right")
        self.toggle = ttk.Button(btns, text="Create an account", style="Link.TButton", command=self._toggle)
        self.toggle.pack(side="left")

        self.offline_btn = ttk.Button(wrap, text="", style="Link.TButton", command=lambda: self.on_offline())
        self.pw_entry.bind("<Return>", lambda e: self._submit())
        self.user_entry.bind("<Return>", lambda e: self.pw_entry.focus_set())

    def _toggle(self) -> None:
        self._register_mode = not self._register_mode
        if self._register_mode:
            self.mode_lbl.configure(text="Create account")
            self.submit.configure(text="Create account")
            self.toggle.configure(text="I already have an account")
            self.email_lbl.grid(row=4, column=0, sticky="w", pady=4, padx=(0, 12))
            self.email_entry.grid(row=4, column=1, sticky="ew", pady=4)
        else:
            self.mode_lbl.configure(text="Log in")
            self.submit.configure(text="Log in")
            self.toggle.configure(text="Create an account")
            self.email_lbl.grid_forget()
            self.email_entry.grid_forget()
        self.set_error("")

    def _submit(self) -> None:
        s, u, p = self.server.get().strip(), self.username.get().strip(), self.password.get()
        if not s or not u or not p:
            self.set_error("Please fill in server, username and password.")
            return
        if self._register_mode:
            self.on_register(s, u, p, self.email.get().strip(), self.remember.get())
        else:
            self.on_login(s, u, p, self.remember.get())

    # ---- called by the controller
    def set_error(self, text: str) -> None:
        self.error.configure(text=text)

    def set_busy(self, busy: bool) -> None:
        self.submit.state(["disabled"] if busy else ["!disabled"])
        if busy:
            self.set_error("")

    def set_offline_option(self, username: str | None) -> None:
        if username:
            self.offline_btn.configure(text=f"Server unreachable? Continue offline as {username} →")
            self.offline_btn.pack(pady=(14, 0))
        else:
            self.offline_btn.pack_forget()

    def focus_first(self) -> None:
        (self.pw_entry if self.username.get() else self.user_entry).focus_set()
