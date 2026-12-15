from __future__ import annotations

from reflex_common.enums import Difficulty, Modality, TaskType

from ..views.setup_view import SetupView
from .base import Controller


class SetupController(Controller):
    view: SetupView

    def __init__(self, app, view: SetupView):
        super().__init__(app, view)
        view.on_back = lambda: app.navigate("home")
        view.on_continue = self.continue_

    def on_show(self, task: TaskType | None = None, **_) -> None:
        if task is not None:
            self.model.task_type.set(task)
        tone = self.app.tone
        if tone.reliable:
            note = (f"Tones are played with {tone.backend}. Headphones are recommended; sound output "
                    "adds a small, constant device delay to audio reaction times.")
        else:
            note = ("No audio device was found, so tones fall back to the system bell. "
                    "Audio reaction times may be less precise.")
        self.view.show_task(self.model.task_type.get(), self.model.difficulty.get(),
                            self.model.modality.get(), note)

    def continue_(self, level: Difficulty, modality: Modality) -> None:
        if modality not in self.model.task_type.get().supported_modalities:
            modality = Modality.VISUAL
        self.model.difficulty.set(level)
        self.model.modality.set(modality)
        self.app.navigate("instructions")
