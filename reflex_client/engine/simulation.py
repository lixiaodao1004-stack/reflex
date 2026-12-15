"""Deterministic fakes for running the engine without a GUI (tests, demos)."""
from __future__ import annotations

import heapq
import itertools
from typing import Callable

from .clock import HighResClock
from .ports import SearchItem


class FakeClock(HighResClock):
    def __init__(self, start_ns: int = 1_000_000_000):
        self.t = start_ns

    def now_ns(self) -> int:
        return self.t


class ManualScheduler:
    """Virtual time: ``advance(ms)`` fires due callbacks in order."""

    def __init__(self, clock: FakeClock):
        self.clock = clock
        self._q: list[tuple[int, int, Callable[[], None]]] = []
        self._ids = itertools.count()
        self._cancelled: set[int] = set()

    def call_later(self, delay_ms: int, fn: Callable[[], None]) -> int:
        hid = next(self._ids)
        heapq.heappush(self._q, (self.clock.t + int(delay_ms) * 1_000_000, hid, fn))
        return hid

    def cancel(self, handle: int) -> None:
        self._cancelled.add(handle)

    def advance(self, ms: float) -> None:
        target = self.clock.t + int(ms * 1_000_000)
        while self._q and self._q[0][0] <= target:
            when, hid, fn = heapq.heappop(self._q)
            if hid in self._cancelled:
                continue
            self.clock.t = max(self.clock.t, when)
            fn()
        self.clock.t = target

    def next_due_ms(self) -> float | None:
        live = [w for w, h, _ in self._q if h not in self._cancelled]
        if not live:
            return None
        return (min(live) - self.clock.t) / 1_000_000

    def run_until_idle(self, limit_ms: float = 10_000_000) -> None:
        spent = 0.0
        while (d := self.next_due_ms()) is not None and spent < limit_ms:
            self.advance(max(d, 0))
            spent += max(d, 0)


class RecordingPresenter:
    """Records presenter calls instead of drawing."""

    def __init__(self):
        self.calls: list[tuple] = []
        self.visible: tuple | None = None

    def show_fixation(self): self.calls.append(("fixation",))
    def show_shape(self, shape, color):
        self.visible = ("shape", shape, color)
        self.calls.append(self.visible)
    def show_search_array(self, items: list[SearchItem]):
        self.visible = ("search", len(items))
        self.calls.append(self.visible)
    def play_tone(self, freq_hz, duration_ms):
        self.visible = ("tone", freq_hz)
        self.calls.append(("tone", freq_hz, duration_ms))
    def hide_stimulus(self):
        self.visible = None
        self.calls.append(("hide",))
    def show_feedback(self, text, positive): self.calls.append(("feedback", text, positive))
    def clear(self):
        self.visible = None
        self.calls.append(("clear",))
    def flush(self): pass

    @property
    def stimulus_visible(self) -> bool:
        return self.visible is not None
