from __future__ import annotations

from reflex_common.enums import SessionStatus

from ...engine.input_handler import InputHandler
from ...engine.session import TestSession
from ...model.app_model import Progress
from ..views.runner_view import RunnerView
from .base import Controller


class RunnerController(Controller):
    """Drives one test session on the runner screen.

    While Practice/Running the sync service is paused, so the trial loop never
    shares the event loop with network activity.
    """

    view: RunnerView

    def __init__(self, app, view: RunnerView):
        super().__init__(app, view)
        self.input = InputHandler(app.clock, self._on_key)
        self.session: TestSession | None = None
        self._bind_id: str | None = None
        view.on_begin_test = self.begin_test

    # ------------------------------------------------------------------ lifecycle
    def on_show(self, practice: bool = True, **_) -> None:
        s = self.model.session.get()
        if s is None or s.status is not SessionStatus.READY:
            self.app.navigate("instructions")
            return
        self.session = s
        s.observers.append(self)
        self.view.set_legend(s.task.key_legend())
        self.view.show_overlay(False)
        self.view.canvas.delete("all")
        total = s.config.practice_trial_count if practice else s.trial_total
        self.model.progress.set(Progress(0, total, practice))
        if self.app.sync is not None:
            self.app.sync.pause()
        self._bind_id = self.app.root.bind("<KeyPress>", self._tk_key)
        self.view.canvas.focus_set()
        # Short pause so the window has settled before the first trial.
        self.app.root.after(700, lambda: self._start(s, practice))

    def _start(self, s: TestSession, practice: bool) -> None:
        if self.session is not s or s.status is not SessionStatus.READY:
            return
        if practice:
            s.start()
        else:
            s.skip_practice()

    def on_hide(self) -> None:
        self._release()

    def _release(self) -> None:
        if self._bind_id is not None:
            self.app.root.unbind("<KeyPress>", self._bind_id)
            self._bind_id = None
        if self.session is not None and self in self.session.observers:
            self.session.observers.remove(self)
        if self.app.sync is not None:
            self.app.sync.resume()

    # ------------------------------------------------------------------ input
    def _tk_key(self, event):
        keysym = event.keysym
        if keysym == "Escape":
            self.quit()
            return "break"
        if keysym in ("Return", "KP_Enter") and self.view.overlay_visible:
            self.begin_test()
            return "break"
        self.input.key_down(keysym)
        return "break"

    def _on_key(self, key: str, t_ns: int) -> bool:
        return self.session.key_pressed(key, t_ns) if self.session else False

    # ------------------------------------------------------------------ actions
    def begin_test(self) -> None:
        if self.session and self.session.status is SessionStatus.PRACTICE and self.session.practice_complete:
            self.view.show_overlay(False)
            self.view.canvas.focus_set()
            self.session.begin_trials()

    def quit(self) -> None:
        s = self.session
        if s and s.status in (SessionStatus.READY, SessionStatus.PRACTICE, SessionStatus.RUNNING):
            s.quit()

    # ------------------------------------------------------------------ SessionObserver
    def on_state_changed(self, s: TestSession, old: SessionStatus, new: SessionStatus) -> None:
        if new is SessionStatus.RUNNING:
            self.view.show_overlay(False)
            self.model.progress.set(Progress(0, s.trial_total, False))
        elif new is SessionStatus.FINISHED:
            self._release()
            # navigate on the next tick so every observer has seen FINISHED first
            self.app.root.after(0, lambda: self.app.navigate("report", session=s))
        elif new is SessionStatus.CANCELLED:
            self._release()
            self.app.root.after(0, lambda: self.app.navigate(
                "instructions", note="Session cancelled - nothing was saved"))

    def on_progress(self, s: TestSession, done: int, total: int, practice: bool) -> None:
        self.model.progress.set(Progress(done, total, practice))
        if practice and s.practice_complete and s.status is SessionStatus.PRACTICE:
            self.view.show_overlay(True)
