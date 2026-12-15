"""Small canvas charts (no plotting library needed).

Following the data-viz rules: one y-axis per chart (RT and accuracy are two
charts, never a dual axis), 2 px lines, 8 px markers, recessive grid, hover
tooltips, text in text colours rather than series colours.
"""
from __future__ import annotations

import math
import tkinter as tk
from dataclasses import dataclass
from typing import Callable, Sequence

from .. import theme

SERIES_1 = "#257de0"   # validated categorical slot 1 (blue)
SERIES_2 = "#f47230"   # slot 2 (orange) - relief: legend + table view
GRID = "#E6E8EC"
AXIS_TEXT = theme.MUTED


def _nice_ticks(lo: float, hi: float, n: int = 4) -> list[float]:
    if hi <= lo:
        hi = lo + 1
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = min((s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw), default=raw)
    start = math.floor(lo / step) * step
    ticks, v = [], start
    while v <= hi + step * 0.001:
        ticks.append(round(v, 6))
        v += step
    return ticks


class _Tooltip:
    def __init__(self, canvas: tk.Canvas):
        self.c = canvas

    def show(self, x: float, y: float, text: str) -> None:
        self.hide()
        t = self.c.create_text(0, 0, text=text, anchor="nw", fill="white", font=theme.font(9), tags=("tip",))
        x0, y0, x1, y1 = self.c.bbox(t)
        w, h = x1 - x0 + 12, y1 - y0 + 8
        cw = self.c.winfo_width()
        px = x + 12 if x + 12 + w < cw else x - 12 - w
        py = max(2, y - h - 8)
        self.c.coords(t, px + 6, py + 4)
        r = self.c.create_rectangle(px, py, px + w, py + h, fill="#262A33", outline="", tags=("tip",))
        self.c.tag_raise(t, r)

    def hide(self) -> None:
        self.c.delete("tip")


@dataclass
class Point:
    x_label: str
    y: float | None
    tooltip: str = ""


class LineChart(tk.Canvas):
    """Single-series line chart with markers, a crosshair and a tooltip."""

    PAD_L, PAD_R, PAD_T, PAD_B = 56, 18, 30, 34

    def __init__(self, master, title: str, y_format: Callable[[float], str] = lambda v: f"{v:.0f}",
                 y_min: float | None = None, y_max: float | None = None, color: str = SERIES_1, **kw):
        super().__init__(master, background=theme.CARD, highlightthickness=0, height=220, **kw)
        self.title, self.y_format, self.color = title, y_format, color
        self.y_min_fixed, self.y_max_fixed = y_min, y_max
        self.points: list[Point] = []
        self.empty_text = "No data yet"
        self._xy: list[tuple[float, float, Point]] = []
        self.tip = _Tooltip(self)
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", lambda e: (self.delete("hover"), self.tip.hide()))

    def set_points(self, points: Sequence[Point], empty_text: str = "No data yet") -> None:
        self.points = list(points)
        self.empty_text = empty_text
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(self.winfo_width(), 200), max(self.winfo_height(), 120)
        self.create_text(self.PAD_L, 8, text=self.title, anchor="nw", fill=theme.TEXT, font=theme.font(10, "bold"))
        vals = [p.y for p in self.points if p.y is not None]
        if not vals:
            self.create_text(w / 2, h / 2, text=self.empty_text, fill=AXIS_TEXT, font=theme.font(10))
            self._xy = []
            return
        lo = self.y_min_fixed if self.y_min_fixed is not None else min(vals)
        hi = self.y_max_fixed if self.y_max_fixed is not None else max(vals)
        if self.y_min_fixed is None:
            span = (hi - lo) or max(1.0, abs(hi) * 0.1)
            lo, hi = lo - span * 0.15, hi + span * 0.15
        ticks = _nice_ticks(lo, hi)
        lo, hi = min(ticks[0], lo), max(ticks[-1], hi)
        x0, x1, y0, y1 = self.PAD_L, w - self.PAD_R, self.PAD_T, h - self.PAD_B

        def sy(v): return y1 - (v - lo) / (hi - lo) * (y1 - y0)

        for t in ticks:
            yy = sy(t)
            self.create_line(x0, yy, x1, yy, fill=GRID)
            self.create_text(x0 - 8, yy, text=self.y_format(t), anchor="e", fill=AXIS_TEXT, font=theme.font(9))
        n = len(self.points)

        def sx(i): return x0 + (x1 - x0) * (0.5 if n == 1 else i / (n - 1))

        # x labels: first, last and a few in between
        step = max(1, math.ceil(n / 6))
        for i, p in enumerate(self.points):
            if i % step == 0 or i == n - 1:
                self.create_text(sx(i), y1 + 14, text=p.x_label, fill=AXIS_TEXT, font=theme.font(8))
        self._xy = [(sx(i), sy(p.y), p) for i, p in enumerate(self.points) if p.y is not None]
        coords = [c for x, y, _ in self._xy for c in (x, y)]
        if len(coords) >= 4:
            self.create_line(*coords, fill=self.color, width=2, capstyle="round", joinstyle="round")
        for x, y, _ in self._xy:   # 8 px markers with a surface ring
            self.create_oval(x - 5, y - 5, x + 5, y + 5, fill=theme.CARD, outline="")
            self.create_oval(x - 4, y - 4, x + 4, y + 4, fill=self.color, outline="")

    def _on_motion(self, e) -> None:
        if not self._xy:
            return
        x, y, p = min(self._xy, key=lambda t: abs(t[0] - e.x))
        self.delete("hover")
        self.create_line(x, self.PAD_T, x, self.winfo_height() - self.PAD_B, fill="#B8BDC7", dash=(3, 3), tags=("hover",))
        self.create_oval(x - 6, y - 6, x + 6, y + 6, outline=self.color, width=2, tags=("hover",))
        self.tip.show(x, y, p.tooltip or f"{p.x_label}: {self.y_format(p.y)}")


class TrialChart(tk.Canvas):
    """Reaction time of every trial. Correct responses are blue dots on the
    RT axis; trials without a usable RT sit in a separate lane underneath:
    hollow blue = correctly withheld (no-go), orange cross = error."""

    PAD_L, PAD_R, PAD_T, PAD_B = 64, 18, 40, 44

    def __init__(self, master, **kw):
        super().__init__(master, background=theme.CARD, highlightthickness=0, height=210, **kw)
        self.trials: list = []
        self.median: float | None = None
        self._hits: list[tuple[float, float, str]] = []
        self.tip = _Tooltip(self)
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", lambda e: (self.delete("hover"), self.tip.hide()))

    def set_trials(self, trials: list, median: float | None) -> None:
        self.trials, self.median = list(trials), median
        self.redraw()

    def _legend(self, w: int) -> None:
        items = [("dot", "correct"), ("ring", "correctly withheld"), ("cross", "error / no response")]
        x = w - self.PAD_R
        for kind, text in reversed(items):        # lay out right-to-left
            t = self.create_text(x, 16, text=text, anchor="e", fill=theme.MUTED, font=theme.font(9))
            x0 = self.bbox(t)[0]
            mx = x0 - 9
            if kind == "dot":
                self.create_oval(mx - 4, 12, mx + 4, 20, fill=SERIES_1, outline="")
            elif kind == "ring":
                self.create_oval(mx - 4, 12, mx + 4, 20, outline=SERIES_1, width=2)
            else:
                self._cross(mx, 16, 4)
            x = mx - 18

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(self.winfo_width(), 200), max(self.winfo_height(), 120)
        self.create_text(self.PAD_L, 8, text="Reaction time per trial (ms)", anchor="nw",
                         fill=theme.TEXT, font=theme.font(10, "bold"))
        self._legend(w)
        if not self.trials:
            self.create_text(w / 2, h / 2, text="No trials", fill=AXIS_TEXT, font=theme.font(10))
            return
        rts = [t.reaction_time_ms for t in self.trials if t.is_correct and t.reaction_time_ms is not None]
        hi = max(rts) * 1.15 if rts else 1000
        ticks = _nice_ticks(0, hi)
        hi = ticks[-1]
        x0, x1, y0, y1 = self.PAD_L, w - self.PAD_R, self.PAD_T, h - self.PAD_B
        lane_y = y1 + 22

        def sy(v): return y1 - v / hi * (y1 - y0)

        for t in ticks:
            self.create_line(x0, sy(t), x1, sy(t), fill=GRID)
            self.create_text(x0 - 8, sy(t), text=f"{t:.0f}", anchor="e", fill=AXIS_TEXT, font=theme.font(9))
        self.create_text(x0 - 8, lane_y, text="no RT", anchor="e", fill=AXIS_TEXT, font=theme.font(8))
        n = len(self.trials)

        def sx(i): return x0 + (x1 - x0) * ((i + 0.5) / n)

        if self.median is not None:
            my = sy(self.median)
            self.create_line(x0, my, x1, my, fill=theme.MUTED, dash=(5, 4))
            self.create_text(x0 + 4, my - 3, text=f"median {self.median:.0f} ms", anchor="sw",
                             fill=theme.MUTED, font=theme.font(8))
        self._hits = []
        for i, t in enumerate(self.trials):
            x = sx(i)
            outcome = t.outcome.value if hasattr(t.outcome, "value") else t.outcome
            label = theme.OUTCOME_LABELS.get(outcome, outcome)
            rt = t.reaction_time_ms
            desc = f"Trial {t.trial_number}: {label}" + (f", {rt:.0f} ms" if rt is not None else "")
            if t.is_correct and rt is not None:
                y = sy(rt)
                self.create_oval(x - 5, y - 5, x + 5, y + 5, fill=theme.CARD, outline="")
                self.create_oval(x - 4, y - 4, x + 4, y + 4, fill=SERIES_1, outline="")
            elif t.is_correct:
                y = lane_y
                self.create_oval(x - 4, y - 4, x + 4, y + 4, outline=SERIES_1, width=2)
            else:
                y = lane_y
                self._cross(x, y, 4)
            self._hits.append((x, y, desc))

    def _cross(self, x, y, r) -> None:
        self.create_line(x - r, y - r, x + r, y + r, fill=SERIES_2, width=2)
        self.create_line(x - r, y + r, x + r, y - r, fill=SERIES_2, width=2)

    def _on_motion(self, e) -> None:
        if not self._hits:
            return
        x, y, desc = min(self._hits, key=lambda t: abs(t[0] - e.x))
        if abs(x - e.x) > 30:
            self.tip.hide()
            self.delete("hover")
            return
        self.delete("hover")
        self.create_oval(x - 7, y - 7, x + 7, y + 7, outline=theme.TEXT, width=1, tags=("hover",))
        self.tip.show(x, y, desc)
