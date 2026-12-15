"""HighResClock / ReactionTimer.

``time.perf_counter_ns()`` is Python's equivalent of Java's
``System.nanoTime()``: monotonic and the highest-resolution clock available.
Wall-clock time is used only for the session's started_at / ended_at.
"""
from __future__ import annotations

import time


class HighResClock:
    def now_ns(self) -> int:
        return time.perf_counter_ns()


class ReactionTimer:
    """Records the stimulus onset and converts a response timestamp to ms."""

    def __init__(self, clock: HighResClock):
        self.clock = clock
        self.onset_ns: int | None = None

    def mark_onset(self) -> int:
        self.onset_ns = self.clock.now_ns()
        return self.onset_ns

    def reset(self) -> None:
        self.onset_ns = None

    @staticmethod
    def ms_between(start_ns: int, end_ns: int) -> float:
        return (end_ns - start_ns) / 1_000_000.0
