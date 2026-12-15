"""Observable property: the Python stand-in for JavaFX property binding.
Views subscribe once; whenever a controller sets a value the view updates."""
from __future__ import annotations

from typing import Callable, Generic, TypeVar

T = TypeVar("T")


class Observable(Generic[T]):
    def __init__(self, value: T):
        self._value = value
        self._subscribers: list[Callable[[T], None]] = []

    def get(self) -> T:
        return self._value

    def set(self, value: T, force: bool = False) -> None:
        if not force and value == self._value:
            return
        self._value = value
        for fn in list(self._subscribers):
            fn(value)

    def subscribe(self, fn: Callable[[T], None], immediate: bool = True) -> Callable[[], None]:
        self._subscribers.append(fn)
        if immediate:
            fn(self._value)

        def unsubscribe() -> None:
            if fn in self._subscribers:
                self._subscribers.remove(fn)
        return unsubscribe
