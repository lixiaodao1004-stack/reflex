from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from reflex_common.difficulty import get_config
from reflex_common.enums import Difficulty, Modality, TaskType

from ...model import AppModel
from .. import theme
from ..widgets.common import Card


def describe_level(task: TaskType, level: Difficulty) -> str:
    c = get_config(task, level)
    parts = [f"{c.trial_count} trials"]
    if task is TaskType.CHOICE_REACTION:
        parts.append(f"{c.choice_count} choices")
    if task is TaskType.VISUAL_SEARCH:
        parts.append(f"{c.distractor_count + 1} letters")
    if task is TaskType.GO_NO_GO:
        parts.append(f"{c.no_go_ratio:.0%} no-go")
    if c.stimulus_duration_ms:
        parts.append(f"stimulus {c.stimulus_duration_ms} ms")
    parts.append(f"respond within {c.response_window_ms} ms")
    return " · ".join(parts)


class SetupView(ttk.Frame):
    """Difficulty and stimulus type for the chosen task."""

    def __init__(self, master, model: AppModel):
        super().__init__(master, padding=(28, 22))
        self.model = model
        self.on_back: Callable[[], None] = lambda: None
        self.on_continue: Callable[[Difficulty, Modality], None] = lambda d, m: None

        self.title = ttk.Label(self, text="", style="Title.TLabel")
        self.title.pack(anchor="w")
        self.desc = ttk.Label(self, text="", style="Muted.TLabel")
        self.desc.pack(anchor="w", pady=(2, 16))

        self.level = tk.StringVar(value=Difficulty.EASY.value)
        self.modality = tk.StringVar(value=Modality.VISUAL.value)

        cols = ttk.Frame(self)
        cols.pack(fill="x")
        cols.columnconfigure((0, 1), weight=1, uniform="c")

        dcard = Card(cols)
        dcard.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        ttk.Label(dcard.body, text="Difficulty", style="CardH2.TLabel").pack(anchor="w", pady=(0, 8))
        self._level_desc: dict[Difficulty, ttk.Label] = {}
        for d in Difficulty:
            ttk.Radiobutton(dcard.body, text=d.value.title(), value=d.value, variable=self.level).pack(anchor="w", pady=(6, 0))
            lbl = ttk.Label(dcard.body, text="", style="CardMuted.TLabel", font=theme.font(9))
            lbl.pack(anchor="w", padx=(24, 0))
            self._level_desc[d] = lbl

        mcard = Card(cols)
        mcard.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        ttk.Label(mcard.body, text="Stimulus", style="CardH2.TLabel").pack(anchor="w", pady=(0, 8))
        self.visual_rb = ttk.Radiobutton(mcard.body, text="Visual (shapes on screen)", value=Modality.VISUAL.value,
                                         variable=self.modality)
        self.visual_rb.pack(anchor="w", pady=(6, 0))
        self.audio_rb = ttk.Radiobutton(mcard.body, text="Audio (tones)", value=Modality.AUDIO.value,
                                        variable=self.modality)
        self.audio_rb.pack(anchor="w", pady=(6, 0))
        self.modality_note = ttk.Label(mcard.body, text="", style="CardMuted.TLabel", font=theme.font(9), wraplength=360)
        self.modality_note.pack(anchor="w", pady=(10, 0))

        nav = ttk.Frame(self)
        nav.pack(fill="x", pady=(18, 0))
        ttk.Button(nav, text="← Back", command=lambda: self.on_back()).pack(side="left")
        ttk.Button(nav, text="Continue to instructions →", style="Accent.TButton",
                   command=lambda: self.on_continue(Difficulty(self.level.get()), Modality(self.modality.get()))
                   ).pack(side="right")

    def show_task(self, task: TaskType, level: Difficulty, modality: Modality, audio_note: str) -> None:
        self.title.configure(text=task.display_name)
        self.desc.configure(text=task.description)
        for d, lbl in self._level_desc.items():
            lbl.configure(text=describe_level(task, d))
        self.level.set(level.value)
        audio_ok = Modality.AUDIO in task.supported_modalities
        self.audio_rb.state(["!disabled"] if audio_ok else ["disabled"])
        if not audio_ok:
            modality = Modality.VISUAL
            self.modality_note.configure(text="Visual search is a visual task, so it has no audio version.")
        else:
            self.modality_note.configure(text=audio_note)
        self.modality.set(modality.value)
