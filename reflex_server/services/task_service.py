from __future__ import annotations

from sqlalchemy.orm import Session

from reflex_common.difficulty import DEFAULT_LEVELS
from reflex_common.dtos import DifficultyLevelDto, TaskTypeDto
from reflex_common.enums import TaskType

from ..models import DifficultyLevel, TaskTypeEntity
from ..repositories import TaskRepository


class TaskService:
    def __init__(self, db: Session):
        self.db = db
        self.tasks = TaskRepository(db)

    def seed_defaults(self) -> None:
        """Insert/refresh TASK_TYPE and DIFFICULTY_LEVEL rows from reflex_common."""
        for tt in TaskType:
            entity = self.tasks.find_task_type(tt.value)
            if entity is None:
                entity = TaskTypeEntity(name=tt.value, description=tt.description)
                self.tasks.save(entity)
            else:
                entity.description = tt.description
        for (tt, level), cfg in DEFAULT_LEVELS.items():
            row = self.tasks.find_level(tt.value, level.value)
            if row is None:
                row = DifficultyLevel(task_type_id=self.tasks.find_task_type(tt.value).id, level_name=level.value)
            row.trial_count = cfg.trial_count
            row.stimulus_duration_ms = cfg.stimulus_duration_ms
            row.response_window_ms = cfg.response_window_ms
            row.distractor_count = cfg.distractor_count
            row.no_go_ratio = cfg.no_go_ratio
            row.choice_count = cfg.choice_count
            self.tasks.save(row)
        self.db.commit()

    def list(self) -> list[TaskTypeDto]:
        out = []
        for e in self.tasks.list_task_types():
            tt = TaskType(e.name)
            out.append(TaskTypeDto(
                id=e.id, name=tt, display_name=tt.display_name, description=e.description,
                levels=[DifficultyLevelDto(
                    id=lv.id, level_name=lv.level_name, trial_count=lv.trial_count,
                    stimulus_duration_ms=lv.stimulus_duration_ms, response_window_ms=lv.response_window_ms,
                    distractor_count=lv.distractor_count, no_go_ratio=lv.no_go_ratio,
                    choice_count=lv.choice_count) for lv in e.levels]))
        return out
