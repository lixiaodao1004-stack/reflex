from __future__ import annotations

from tkinter import ttk
from typing import Callable

from ...model import AppModel
from ...model.app_model import SyncStatus
from .. import theme
from ..widgets.charts import TrialChart
from ..widgets.common import Card, MetricTile, StatusPill, fmt_ms, fmt_pct, make_table


class ReportView(ttk.Frame):
    """Post-session report: RT statistics, accuracy, error breakdown, trials."""

    def __init__(self, master, model: AppModel):
        super().__init__(master, padding=(28, 18))
        self.on_train_again: Callable[[], None] = lambda: None
        self.on_history: Callable[[], None] = lambda: None
        self.on_home: Callable[[], None] = lambda: None
        self.on_retry: Callable[[], None] = lambda: None

        head = ttk.Frame(self)
        head.pack(fill="x")
        left = ttk.Frame(head)
        left.pack(side="left")
        self.title = ttk.Label(left, text="Session report", style="Title.TLabel")
        self.title.pack(anchor="w")
        self.subtitle = ttk.Label(left, text="", style="Muted.TLabel")
        self.subtitle.pack(anchor="w")
        right = ttk.Frame(head)
        right.pack(side="right")
        self.pill = StatusPill(right)
        self.pill.pack(side="left")
        self.retry_btn = ttk.Button(right, text="Retry upload", style="Small.TButton", command=lambda: self.on_retry())

        tiles = ttk.Frame(self)
        tiles.pack(fill="x", pady=(14, 8))
        tiles.columnconfigure(tuple(range(4)), weight=1, uniform="t")
        self.t_median = MetricTile(tiles, "Median reaction time")
        self.t_mean = MetricTile(tiles, "Mean reaction time")
        self.t_sd = MetricTile(tiles, "Variability (SD)")
        self.t_acc = MetricTile(tiles, "Accuracy")
        for i, t in enumerate((self.t_median, self.t_mean, self.t_sd, self.t_acc)):
            t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))

        errs = Card(self, padding=10)
        errs.pack(fill="x", pady=(0, 8))
        self.err_lbl = ttk.Label(errs.body, text="", style="Card.TLabel")
        self.err_lbl.pack(anchor="w")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True)
        chart_tab = ttk.Frame(nb, style="Card.TFrame", padding=6)
        self.chart = TrialChart(chart_tab)
        self.chart.pack(fill="both", expand=True)
        nb.add(chart_tab, text="Chart")
        table_tab = ttk.Frame(nb, padding=6)
        self.table = make_table(table_tab, [
            ("n", "#", 40, "center"), ("stim", "Stimulus", 200, "w"), ("exp", "Expected", 80, "center"),
            ("resp", "Response", 80, "center"), ("rt", "RT (ms)", 80, "e"), ("out", "Outcome", 150, "w")],
            height=8)
        self.table.frame.pack(fill="both", expand=True)
        nb.add(table_tab, text="Trials table")

        nav = ttk.Frame(self)
        nav.pack(fill="x", pady=(10, 0))
        ttk.Button(nav, text="Home", command=lambda: self.on_home()).pack(side="left")
        ttk.Button(nav, text="History", command=lambda: self.on_history()).pack(side="left", padx=8)
        self.again_btn = ttk.Button(nav, text="Train again ↻", style="Accent.TButton",
                                    command=lambda: self.on_train_again())
        self.again_btn.pack(side="right")

        model.sync_status.subscribe(self._set_sync)

    def _set_sync(self, st: SyncStatus) -> None:
        self.pill.set(st.kind, st.message)
        if st.kind in ("waiting", "auth"):
            self.retry_btn.pack(side="left", padx=(8, 0))
        else:
            self.retry_btn.pack_forget()

    def show(self, title: str, subtitle: str, report, trials: list, can_train_again: bool = True) -> None:
        self.title.configure(text=title)
        self.subtitle.configure(text=subtitle)
        g = (lambda k: getattr(report, k, None)) if report is not None else (lambda k: None)
        self.t_median.set(fmt_ms(g("median_rt_ms")),
                          f"range {fmt_ms(g('min_rt_ms'))} - {fmt_ms(g('max_rt_ms'))}" if g("min_rt_ms") else "")
        self.t_mean.set(fmt_ms(g("mean_rt_ms")), "correct responses only")
        self.t_sd.set(fmt_ms(g("sd_rt_ms")), "lower = more consistent")
        total, correct = g("total_trials") or 0, g("correct_count") or 0
        self.t_acc.set(fmt_pct(g("accuracy")), f"{correct} of {total} trials correct")
        self.err_lbl.configure(text=(
            f"Errors —  Wrong key: {g('error_count') or 0}     Misses / timeouts: {g('miss_count') or 0}     "
            f"False alarms: {g('false_alarm_count') or 0}     Anticipations (< 100 ms or early): "
            f"{g('anticipation_count') or 0}"))
        self.chart.set_trials(trials, g("median_rt_ms"))
        self.table.delete(*self.table.get_children())
        for t in trials:
            outcome = t.outcome.value if hasattr(t.outcome, "value") else str(t.outcome)
            self.table.insert("", "end", values=(
                t.trial_number, t.stimulus, t.expected_key or "-", t.response_key or "-",
                "-" if t.reaction_time_ms is None else f"{t.reaction_time_ms:.0f}",
                theme.OUTCOME_LABELS.get(outcome, outcome)), tags=() if t.is_correct else ("error",))
        self.again_btn.state(["!disabled"] if can_train_again else ["disabled"])
