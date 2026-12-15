"""TaskFactory (Factory Method): controllers never need to know which task
class exists. Adding a fifth task = one new subclass + one line below."""
from __future__ import annotations

import random

from reflex_common.difficulty import DifficultyConfig, get_config
from reflex_common.enums import Difficulty, Modality, TaskType

from .clock import HighResClock
from .ports import Scheduler, StimulusPresenter
from .task_base import AbstractReactionTask
from .tasks import (ChoiceReactionTask, GoNoGoTask, SimpleReactionTask,
                    VisualSearchTask)


class TaskFactory:
    _registry: dict[TaskType, type[AbstractReactionTask]] = {
        TaskType.SIMPLE_REACTION: SimpleReactionTask,
        TaskType.CHOICE_REACTION: ChoiceReactionTask,
        TaskType.VISUAL_SEARCH: VisualSearchTask,
        TaskType.GO_NO_GO: GoNoGoTask,
    }

    @classmethod
    def create(cls, task_type: TaskType, level: Difficulty, modality: Modality, *,
               presenter: StimulusPresenter, scheduler: Scheduler,
               clock: HighResClock | None = None, rng: random.Random | None = None,
               config: DifficultyConfig | None = None, feedback_in_test: bool = False
               ) -> AbstractReactionTask:
        task_cls = cls._registry[TaskType(task_type)]
        cfg = config or get_config(task_type, level)
        return task_cls(cfg, Modality(modality), presenter, scheduler, clock=clock, rng=rng,
                        feedback_in_test=feedback_in_test)

    @classmethod
    def register(cls, task_type: TaskType, task_cls: type[AbstractReactionTask]) -> None:
        cls._registry[task_type] = task_cls
