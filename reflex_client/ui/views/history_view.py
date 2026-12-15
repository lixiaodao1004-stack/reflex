from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from reflex_common.enums import Difficulty, Modality, TaskType

from .. import theme
from ..widgets.charts import LineChart, Point
from ..widgets.common import Card, fmt_ms, fmt_pct, make_table

ALL = "All"


class HistoryView(ttk.Frame):
    """Past sessions: filter by task, open a report, compare two, progress chart."""

    def __init__(self, master):
        super().__init__(master, padding=(28, 18))
        self.on_filter: Callable[[TaskType | None, Difficulty | None, Modality | None], None] = lambda *a: None
        self.on_open: Callable[[str], None] = lambda sid: None
        self.on_compare: Callable[[str, str], None] = lambda a, b: None

        ttk.Label(self, text="History", style="Title.TLabel").pack(anchor="w")

        # filters in one row above the content
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(10, 10))
        self.task = tk.StringVar(value=ALL)
        self.level = tk.StringVar(value=ALL)
        self.modality = tk.StringVar(value=ALL)
        self._task_names = {ALL: None, **{t.display_name: t for t in TaskType}}
        for label, var, values in (
            ("Task", self.task, list(self._task_names)),
            ("Difficulty", self.level, [ALL] + [d.value.title() for d in Difficulty]),
            ("Stimulus", self.modality, [ALL] + [m.value.title() for m in Modality]),
        ):
            ttk.Label(bar, text=label).pack(side="left", padx=(0, 6))
            cb = ttk.Combobox(bar, textvariable=var, values=values, state="readonly", width=16)
            cb.pack(side="left", padx=(0, 16))
            cb.bind("<<ComboboxSelected>>", lambda e: self._filter_changed())
        ttk.Button(bar, text="Refresh", command=self._filter_changed).pack(side="left")
        self.status = ttk.Label(bar, text="", style="Muted.TLabel")
        self.status.pack(side="right")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)

        # --- sessions tab
        tab = ttk.Frame(self.nb, padding=8)
        self.table = make_table(tab, [
            ("date", "Date", 140, "w"), ("task", "Task", 140, "w"), ("level", "Difficulty", 80, "center"),
            ("mod", "Stimulus", 70, "center"), ("trials", "Trials", 60, "center"),
            ("median", "Median RT", 90, "e"), ("acc", "Accuracy", 80, "e"), ("err", "Errors", 60, "e")],
            height=12, selectmode="extended")
        self.table.frame.pack(fill="both", expand=True)
        self.table.bind("<Double-1>", lambda e: self._open())
        btns = ttk.Frame(tab)
        btns.pack(fill="x", pady=(8, 0))
        ttk.Label(btns, text="Tip: Ctrl/Cmd-click to select two sessions to compare.", style="Muted.TLabel").pack(side="left")
        self.compare_btn = ttk.Button(btns, text="Compare selected", style="Accent.TButton", command=self._compare)
        self.compare_btn.pack(side="right")
        ttk.Button(btns, text="Open report", command=self._open).pack(side="right", padx=8)
        self.nb.add(tab, text="Sessions")

        # --- progress tab: two charts, one axis each (no dual axis)
        ptab = ttk.Frame(self.nb, padding=8)
        self.progress_note = ttk.Label(ptab, text="", style="Muted.TLabel")
        self.progress_note.pack(anchor="w", pady=(0, 6))
        c1 = Card(ptab, padding=4)
        c1.pack(fill="both", expand=True, pady=(0, 6))
        self.rt_chart = LineChart(c1.body, "Median reaction time (ms)")
        self.rt_chart.pack(fill="both", expand=True)
        c2 = Card(ptab, padding=4)
        c2.pack(fill="both", expand=True)
        self.acc_chart = LineChart(c2.body, "Accuracy (%)", y_format=lambda v: f"{v:.0f}%", y_min=0, y_max=100)
        self.acc_chart.pack(fill="both", expand=True)
        self.nb.add(ptab, text="Progress chart")

        # --- comparison tab
        ctab = ttk.Frame(self.nb, padding=8)
        self.cmp_summary = ttk.Label(ctab, text="Select two sessions on the Sessions tab and press Compare.",
                                     style="H2.TLabel", wraplength=900, justify="left")
        self.cmp_summary.pack(anchor="w", pady=(4, 4))
        self.cmp_heads = ttk.Label(ctab, text="", style="Muted.TLabel", justify="left")
        self.cmp_heads.pack(anchor="w", pady=(0, 8))
        self.cmp_table = make_table(ctab, [
            ("metric", "Metric", 200, "w"), ("a", "Earlier (A)", 120, "e"), ("b", "Later (B)", 120, "e"),
            ("d", "Change", 120, "e"), ("pct", "% change", 90, "e"), ("v", "", 120, "w")], height=8)
        self.cmp_table.frame.pack(fill="both", expand=True)
        self.nb.add(ctab, text="Comparison")
        self.cmp_tab = ctab

    # ---- user actions -> controller
    def _filter_changed(self) -> None:
        self.on_filter(*self.filters())

    def filters(self):
        t = self._task_names[self.task.get()]
        lv = None if self.level.get() == ALL else Difficulty(self.level.get().upper())
        m = None if self.modality.get() == ALL else Modality(self.modality.get().upper())
        return t, lv, m

    def _selected(self) -> list[str]:
        return list(self.table.selection())

    def _open(self) -> None:
        sel = self._selected()
        if len(sel) == 1:
            self.on_open(sel[0])
        else:
            self.set_status("Select one session to open its report.")

    def _compare(self) -> None:
        sel = self._selected()
        if len(sel) != 2:
            self.set_status("Select exactly two sessions to compare.")
            return
        self.on_compare(sel[0], sel[1])

    # ---- controller -> view
    def set_status(self, text: str) -> None:
        self.status.configure(text=text)

    def show_sessions(self, items: list) -> None:
        self.table.delete(*self.table.get_children())
        for s in items:
            r = s.report
            errors = 0 if r is None else (r.error_count + r.miss_count + r.false_alarm_count + r.anticipation_count)
            self.table.insert("", "end", iid=s.id, values=(
                s.started_at.astimezone().strftime("%Y-%m-%d %H:%M"), s.task_type.display_name,
                s.difficulty.value.title(), s.modality.value.title(), s.trial_count,
                fmt_ms(r and r.median_rt_ms), fmt_pct(r and r.accuracy), errors))

    def show_progress(self, task: TaskType | None, points: list) -> None:
        if task is None:
            self.progress_note.configure(text="Choose a task in the filter above to see your progress over time.")
            self.rt_chart.set_points([], "Choose a task")
            self.acc_chart.set_points([], "Choose a task")
            return
        self.progress_note.configure(text=f"{task.display_name}: {len(points)} session(s), oldest to newest.")
        rt, acc = [], []
        for p in points:
            label = p.started_at.astimezone().strftime("%m-%d")
            when = p.started_at.astimezone().strftime("%Y-%m-%d %H:%M")
            extra = f"{p.difficulty.value.title()}, {p.modality.value.title()}"
            rt.append(Point(label, p.median_rt_ms, f"{when}\n{fmt_ms(p.median_rt_ms)} median ({extra})"))
            acc.append(Point(label, p.accuracy * 100, f"{when}\n{p.accuracy * 100:.1f}% accuracy ({extra})"))
        self.rt_chart.set_points(rt, "No sessions for this task yet")
        self.acc_chart.set_points(acc, "No sessions for this task yet")

    def show_comparison(self, c) -> None:
        self.cmp_summary.configure(text=c.summary)

        def desc(s):
            return (f"{s.started_at.astimezone():%Y-%m-%d %H:%M} · {s.task_type.display_name} · "
                    f"{s.difficulty.value.title()} · {s.modality.value.title()}")
        self.cmp_heads.configure(text=f"A: {desc(c.a)}\nB: {desc(c.b)}")
        names = {"median_rt_ms": "Median RT", "mean_rt_ms": "Mean RT", "sd_rt_ms": "Variability (SD)",
                 "accuracy": "Accuracy", "anticipation_count": "Anticipations", "miss_count": "Misses",
                 "false_alarm_count": "False alarms", "error_count": "Wrong keys"}
        self.cmp_table.delete(*self.cmp_table.get_children())
        for key, label in names.items():
            m = c.metrics[key]
            if key == "accuracy":
                def f(v): return fmt_pct(v)
                d = "-" if m.delta is None else f"{m.delta * 100:+.1f} pts"
            elif key.endswith("_ms"):
                def f(v): return fmt_ms(v)
                d = "-" if m.delta is None else f"{m.delta:+.0f} ms"
            else:
                def f(v): return "-" if v is None else f"{v:.0f}"
                d = "-" if m.delta is None else f"{m.delta:+.0f}"
            verdict = {True: "↑ better", False: "↓ worse", None: "– same"}[m.improved]
            pct = "-" if m.percent_change is None else f"{m.percent_change:+.1f}%"
            self.cmp_table.insert("", "end", values=(label, f(m.a), f(m.b), d, pct, verdict))
        self.nb.select(self.cmp_tab)
