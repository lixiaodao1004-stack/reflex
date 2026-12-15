from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from ...model import AppModel
from ...model.app_model import Progress
from .. import theme


class RunnerView(tk.Frame):
    """Test screen: dark stage canvas with progress bar and key legend."""

    def __init__(self, master, model: AppModel):
        super().__init__(master, background=theme.STAGE)
        self.on_begin_test: Callable[[], None] = lambda: None

        top = tk.Frame(self, background=theme.STAGE)
        top.pack(fill="x", padx=20, pady=(12, 4))
        self.phase = tk.Label(top, text="", bg=theme.STAGE, font=theme.font(11, "bold"))
        self.phase.pack(side="left")
        self.counter = tk.Label(top, text="", bg=theme.STAGE, fg=theme.STAGE_TEXT, font=theme.font(11))
        self.counter.pack(side="left", padx=14)
        tk.Label(top, text="Esc = quit (not saved)", bg=theme.STAGE, fg="#6B7280",
                 font=theme.font(9)).pack(side="right")
        self.bar = ttk.Progressbar(self, orient="horizontal", mode="determinate", maximum=1)
        self.bar.pack(fill="x", padx=20)

        self.canvas = tk.Canvas(self, background=theme.STAGE, highlightthickness=0, width=900, height=520)
        self.canvas.pack(fill="both", expand=True, padx=20, pady=10)
        try:
            self.canvas.configure(cursor="none")
        except tk.TclError:
            pass

        self.legend = tk.Label(self, text="", bg=theme.STAGE, fg=theme.STAGE_TEXT, font=theme.font(11))
        self.legend.pack(pady=(0, 14))

        # overlay shown when practice is complete
        self.overlay = tk.Frame(self.canvas, background="#22252C", padx=28, pady=22)
        tk.Label(self.overlay, text="Practice complete", bg="#22252C", fg="white",
                 font=theme.font(18, "bold")).pack()
        tk.Label(self.overlay, text="The real test starts now. Results from here on are scored and saved.",
                 bg="#22252C", fg=theme.STAGE_TEXT, font=theme.font(11)).pack(pady=(6, 14))
        ttk.Button(self.overlay, text="Begin test  (Enter)", style="Accent.TButton",
                   command=lambda: self.on_begin_test()).pack()
        self._overlay_id: int | None = None

        model.progress.subscribe(self._set_progress)

    def _set_progress(self, p: Progress) -> None:
        if p.total == 0:
            return
        if p.practice:
            self.phase.configure(text="PRACTICE", fg="#F5B841")
        else:
            self.phase.configure(text="TEST", fg="#7AA7FF")
        shown = min(p.done + 1, p.total) if p.done < p.total else p.total
        self.counter.configure(text=f"Trial {shown} / {p.total}")
        self.bar.configure(maximum=p.total, value=p.done)

    def set_legend(self, legend: list[tuple[str, str]]) -> None:
        self.legend.configure(text="      ".join(f"[{k}]  {m}" for k, m in legend))

    def show_overlay(self, show: bool) -> None:
        if show and self._overlay_id is None:
            self.canvas.delete("fix", "stim", "feedback")
            w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
            self._overlay_id = self.canvas.create_window(w / 2, h / 2, window=self.overlay)
            try:
                self.canvas.configure(cursor="")
            except tk.TclError:
                pass
        elif not show and self._overlay_id is not None:
            self.canvas.delete(self._overlay_id)
            self._overlay_id = None
            try:
                self.canvas.configure(cursor="none")
            except tk.TclError:
                pass

    @property
    def overlay_visible(self) -> bool:
        return self._overlay_id is not None
