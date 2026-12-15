"""Interfaces the engine depends on (implemented by the UI or by test fakes)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Protocol


class Scheduler(Protocol):
    """Runs a callback later on the UI thread (Tk ``after`` in the real app)."""

    def call_later(self, delay_ms: int, fn: Callable[[], None]) -> Any: ...

    def cancel(self, handle: Any) -> None: ...


@dataclass(frozen=True)
class SearchItem:
    """One letter of a visual-search array; x/y are fractions of the canvas."""

    x: float
    y: float
    letter: str
    angle: int


class StimulusPresenter(Protocol):
    """Shows or plays stimuli. ``flush()`` must return only once the drawing
    has been handed to the window system, so the onset timestamp taken right
    after it is as close as possible to the actual frame."""

    def show_fixation(self) -> None: ...

    def show_shape(self, shape: str, color: str) -> None: ...

    def show_search_array(self, items: list[SearchItem]) -> None: ...

    def play_tone(self, freq_hz: float, duration_ms: int) -> None: ...

    def hide_stimulus(self) -> None: ...

    def show_feedback(self, text: str, positive: bool) -> None: ...

    def clear(self) -> None: ...

    def flush(self) -> None: ...
