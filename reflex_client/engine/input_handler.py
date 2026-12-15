"""InputHandler: timestamps key presses the moment they arrive and forwards
normalised key names to the active session."""
from __future__ import annotations

from typing import Callable

from .clock import HighResClock

_ALIASES = {"space": "SPACE", " ": "SPACE", "escape": "ESCAPE", "return": "ENTER", "kp_enter": "ENTER"}


def normalize_key(keysym: str | None) -> str | None:
    if not keysym:
        return None
    k = keysym.lower()
    if k in _ALIASES:
        return _ALIASES[k]
    if len(k) == 1 and k.isalnum():
        return k.upper()
    return None


class InputHandler:
    def __init__(self, clock: HighResClock, on_key: Callable[[str, int], bool]):
        self.clock = clock
        self.on_key = on_key
        self.enabled = True

    def key_down(self, keysym: str) -> bool:
        t_ns = self.clock.now_ns()        # first thing: timestamp
        if not self.enabled:
            return False
        key = normalize_key(keysym)
        if key is None:
            return False
        return self.on_key(key, t_ns)
