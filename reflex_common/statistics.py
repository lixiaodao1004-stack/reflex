"""SessionStatistics: the post-session report.

Reaction-time statistics use only correct responses (HITs); anticipations,
misses, false alarms and wrong keys are reported as separate error counts.
"""
from __future__ import annotations

import math
import statistics as _st
from dataclasses import asdict, dataclass
from typing import Iterable, Protocol

from .enums import TrialOutcome


class _TrialLike(Protocol):
    outcome: TrialOutcome
    reaction_time_ms: float | None


@dataclass(frozen=True)
class ReportData:
    total_trials: int
    correct_count: int
    accuracy: float                 # 0..1
    median_rt_ms: float | None
    mean_rt_ms: float | None
    sd_rt_ms: float | None          # sample SD (n-1); None if fewer than 2 RTs
    min_rt_ms: float | None
    max_rt_ms: float | None
    error_count: int                # wrong-key responses
    miss_count: int                 # timeouts / omissions
    false_alarm_count: int          # responses to no-go / non-targets
    anticipation_count: int         # premature or < 100 ms

    @property
    def total_errors(self) -> int:
        return self.error_count + self.miss_count + self.false_alarm_count + self.anticipation_count

    def to_dict(self) -> dict:
        return asdict(self)


def _r(x: float | None, nd: int = 1) -> float | None:
    return None if x is None or math.isnan(x) else round(x, nd)


class SessionStatistics:
    @staticmethod
    def compute(trials: Iterable[_TrialLike]) -> ReportData:
        trials = list(trials)
        outcomes = [TrialOutcome(t.outcome) for t in trials]
        total = len(trials)
        correct = sum(1 for o in outcomes if o.is_correct)
        rts = [
            float(t.reaction_time_ms)
            for t, o in zip(trials, outcomes)
            if o is TrialOutcome.HIT and t.reaction_time_ms is not None
        ]

        def count(o: TrialOutcome) -> int:
            return sum(1 for x in outcomes if x is o)

        return ReportData(
            total_trials=total,
            correct_count=correct,
            accuracy=round(correct / total, 4) if total else 0.0,
            median_rt_ms=_r(_st.median(rts)) if rts else None,
            mean_rt_ms=_r(_st.fmean(rts)) if rts else None,
            sd_rt_ms=_r(_st.stdev(rts)) if len(rts) >= 2 else None,
            min_rt_ms=_r(min(rts)) if rts else None,
            max_rt_ms=_r(max(rts)) if rts else None,
            error_count=count(TrialOutcome.WRONG_KEY),
            miss_count=count(TrialOutcome.MISS),
            false_alarm_count=count(TrialOutcome.FALSE_ALARM),
            anticipation_count=count(TrialOutcome.ANTICIPATION),
        )


def compare_reports(a: ReportData | dict | None, b: ReportData | dict | None) -> dict:
    """Differences b - a for the headline metrics (negative RT delta = faster)."""

    def g(r, k):
        if r is None:
            return None
        return r.get(k) if isinstance(r, dict) else getattr(r, k)

    out: dict[str, dict] = {}
    for key, lower_is_better in (
        ("median_rt_ms", True),
        ("mean_rt_ms", True),
        ("sd_rt_ms", True),
        ("accuracy", False),
        ("anticipation_count", True),
        ("miss_count", True),
        ("false_alarm_count", True),
        ("error_count", True),
    ):
        va, vb = g(a, key), g(b, key)
        delta = None if va is None or vb is None else round(vb - va, 4)
        pct = None
        if delta is not None and va not in (0, None):
            pct = round(100.0 * delta / va, 1)
        improved = None
        if delta is not None and delta != 0:
            improved = (delta < 0) if lower_is_better else (delta > 0)
        out[key] = {"a": va, "b": vb, "delta": delta, "percent_change": pct, "improved": improved}
    return out
