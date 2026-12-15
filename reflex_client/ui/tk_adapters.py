"""Tk implementation of the engine's Scheduler port."""
from __future__ import annotations

import tkinter as tk
from typing import Callable


class TkScheduler:
    def __init__(self, widget: tk.Misc):
        self.widget = widget

    def call_later(self, delay_ms: int, fn: Callable[[], None]) -> str:
        return self.widget.after(max(0, int(delay_ms)), fn)

    def cancel(self, handle: str) -> None:
        try:
            self.widget.after_cancel(handle)
        except tk.TclError:
            pass
