"""TkStimulusPresenter: draws stimuli on a dark canvas and plays tones."""
from __future__ import annotations

import tkinter as tk

from ...engine.ports import SearchItem
from ...engine.tone import ToneGenerator
from .. import theme


class TkStimulusPresenter:
    def __init__(self, canvas: tk.Canvas, tone: ToneGenerator):
        self.canvas = canvas
        self.tone = tone

    # geometry helpers
    def _size(self) -> tuple[int, int]:
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 10 or h < 10:   # not laid out yet
            w, h = int(self.canvas["width"]), int(self.canvas["height"])
        return w, h

    def _center(self) -> tuple[float, float, float]:
        w, h = self._size()
        return w / 2, h / 2, min(w, h)

    # ---- StimulusPresenter port
    def show_fixation(self) -> None:
        cx, cy, m = self._center()
        self.canvas.create_text(cx, cy, text="+", fill=theme.STAGE_TEXT,
                                font=(theme.FAMILY, max(18, int(m * 0.06)), "bold"), tags=("fix",))

    def show_shape(self, shape: str, color: str) -> None:
        self.canvas.delete("fix")
        cx, cy, m = self._center()
        r = m * 0.14
        if shape == "circle":
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=color, outline="", tags=("stim",))
        elif shape == "square":
            r *= 0.9
            self.canvas.create_rectangle(cx - r, cy - r, cx + r, cy + r, fill=color, outline="", tags=("stim",))
        elif shape == "triangle":
            self.canvas.create_polygon(cx, cy - r, cx + r, cy + r * 0.8, cx - r, cy + r * 0.8,
                                       fill=color, outline="", tags=("stim",))
        elif shape == "diamond":
            self.canvas.create_polygon(cx, cy - r, cx + r, cy, cx, cy + r, cx - r, cy,
                                       fill=color, outline="", tags=("stim",))
        else:
            raise ValueError(shape)

    def show_search_array(self, items: list[SearchItem]) -> None:
        self.canvas.delete("fix")
        w, h = self._size()
        size = max(16, int(min(w, h) * 0.05))
        f = (theme.FAMILY, size, "bold")
        for it in items:
            kw = {"angle": it.angle} if it.angle else {}
            try:
                self.canvas.create_text(it.x * w, it.y * h, text=it.letter, fill="#E8EAED",
                                        font=f, tags=("stim",), **kw)
            except tk.TclError:   # very old Tk without text rotation
                self.canvas.create_text(it.x * w, it.y * h, text=it.letter, fill="#E8EAED",
                                        font=f, tags=("stim",))

    def play_tone(self, freq_hz: float, duration_ms: int) -> None:
        self.tone.play(freq_hz, duration_ms)

    def hide_stimulus(self) -> None:
        self.canvas.delete("stim")

    def show_feedback(self, text: str, positive: bool) -> None:
        cx, cy, m = self._center()
        self.canvas.create_text(cx, cy, text=text, fill="#7BD88F" if positive else "#FF8A80",
                                font=(theme.FAMILY, max(16, int(m * 0.045)), "bold"), tags=("feedback",))

    def clear(self) -> None:
        self.canvas.delete("fix", "stim", "feedback")

    def flush(self) -> None:
        # Push pending drawing to the window system before the onset timestamp.
        self.canvas.update_idletasks()
