from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from reflex_common.enums import TaskType

from ...model import AppModel
from .. import theme
from ..widgets.common import Card, fmt_ms, fmt_pct

TASK_ICONS = {
    TaskType.SIMPLE_REACTION: "●",
    TaskType.CHOICE_REACTION: "■ ▲",
    TaskType.VISUAL_SEARCH: "T L L",
    TaskType.GO_NO_GO: "● / ■",
}


class HomeView(ttk.Frame):
    """Choose one of the four training tasks."""

    def __init__(self, master, model: AppModel):
        super().__init__(master, padding=(28, 22))
        self.on_choose_task: Callable[[TaskType], None] = lambda t: None

        self.greeting = ttk.Label(self, text="", style="Title.TLabel")
        self.greeting.pack(anchor="w")
        ttk.Label(self, text="Choose a task. Every session starts with instructions and an optional practice round.",
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 16))

        grid = ttk.Frame(self)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure((0, 1), weight=1, uniform="c")
        grid.rowconfigure((0, 1), weight=1, uniform="r")
        self._stats: dict[TaskType, ttk.Label] = {}
        for i, tt in enumerate(TaskType):
            card = Card(grid, padding=18)
            card.grid(row=i // 2, column=i % 2, sticky="nsew", padx=8, pady=8)
            b = card.body
            tk.Label(b, text=TASK_ICONS[tt], bg=theme.CARD, fg=theme.ACCENT, font=theme.font(16, "bold")).pack(anchor="w")
            ttk.Label(b, text=tt.display_name, style="CardH2.TLabel").pack(anchor="w", pady=(6, 2))
            ttk.Label(b, text=tt.description, style="CardMuted.TLabel", wraplength=380).pack(anchor="w")
            modal = " / ".join(m.value.title() for m in tt.supported_modalities)
            ttk.Label(b, text=f"Stimuli: {modal}", style="CardMuted.TLabel", font=theme.font(9)).pack(anchor="w", pady=(4, 0))
            bottom = ttk.Frame(b, style="Card.TFrame")
            bottom.pack(side="bottom", fill="x", pady=(10, 0))
            stat = ttk.Label(bottom, text="", style="CardMuted.TLabel", font=theme.font(9))
            stat.pack(side="left")
            ttk.Button(bottom, text="Train →", style="Accent.TButton",
                       command=lambda t=tt: self.on_choose_task(t)).pack(side="right")
            self._stats[tt] = stat

        model.username.subscribe(lambda u: self.greeting.configure(text=f"Hi {u}!" if u else "Reflex"))
        model.overview.subscribe(self._set_overview)

    def _set_overview(self, overview: list) -> None:
        by_task = {o.task_type: o for o in overview}
        for tt, lbl in self._stats.items():
            o = by_task.get(tt)
            if o is None or o.session_count == 0:
                lbl.configure(text="No sessions yet")
            else:
                lbl.configure(text=f"{o.session_count} sessions · best median {fmt_ms(o.best_median_rt_ms)}"
                                   f" · accuracy {fmt_pct(o.mean_accuracy)}")
