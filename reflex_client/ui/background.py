"""Runs network calls on worker threads and delivers results on the Tk
thread (Tk widgets must only be touched from the main thread)."""
from __future__ import annotations

import logging
import queue
import threading
import tkinter as tk
from typing import Any, Callable

log = logging.getLogger("reflex.client.bg")


class BackgroundRunner:
    POLL_MS = 50

    def __init__(self, root: tk.Misc):
        self.root = root
        self._q: "queue.Queue[tuple[Callable, Any]]" = queue.Queue()
        self._closed = False
        self.root.after(self.POLL_MS, self._poll)

    def run(self, fn: Callable[[], Any], on_success: Callable[[Any], None] | None = None,
            on_error: Callable[[BaseException], None] | None = None) -> None:
        def worker():
            try:
                result = fn()
            except BaseException as e:  # noqa: BLE001 - delivered to the UI
                if on_error is not None:
                    self._q.put((on_error, e))
                else:
                    log.exception("background task failed")
                return
            if on_success is not None:
                self._q.put((on_success, result))

        threading.Thread(target=worker, daemon=True).start()

    def close(self) -> None:
        self._closed = True

    def _poll(self) -> None:
        if self._closed:
            return
        try:
            while True:
                cb, value = self._q.get_nowait()
                try:
                    cb(value)
                except Exception:
                    log.exception("UI callback failed")
        except queue.Empty:
            pass
        self.root.after(self.POLL_MS, self._poll)
