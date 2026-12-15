from __future__ import annotations

from reflex_common.enums import Modality

from ...engine import TaskFactory, TestSession
from ..views.instructions_view import InstructionsView
from .base import Controller


class InstructionsController(Controller):
    """Creates the task (via TaskFactory) and a fresh TestSession in Ready."""

    view: InstructionsView

    def __init__(self, app, view: InstructionsView):
        super().__init__(app, view)
        view.on_back = lambda: app.navigate("setup")
        view.on_practice = lambda: app.navigate("runner", practice=True)
        view.on_skip_practice = lambda: app.navigate("runner", practice=False)

    def on_show(self, note: str = "", **_) -> None:
        tt, lv, mod = self.model.task_type.get(), self.model.difficulty.get(), self.model.modality.get()
        task = TaskFactory.create(tt, lv, mod, presenter=self.app.presenter, scheduler=self.app.scheduler,
                                  clock=self.app.clock, feedback_in_test=self.app.config.feedback_in_test)
        if mod is Modality.AUDIO:
            self.app.tone.preload(task.tone_frequencies(), task.tone_duration_ms())
        session = TestSession(task, store=self.app.store, clock=self.app.clock)
        self.model.session.set(session, force=True)
        cfg = task.config
        subtitle = f"{lv.value.title()} · {mod.value.title()} stimuli · {cfg.trial_count} trials"
        if note:
            subtitle = f"{note}   —   {subtitle}"
        self.view.show(tt.display_name, subtitle, task.instructions(), task.key_legend(),
                       cfg.practice_trial_count)
