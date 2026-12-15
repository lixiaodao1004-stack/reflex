from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..models import DifficultyLevel, TaskTypeEntity


class TaskRepository:
    """TASK_TYPE and DIFFICULTY_LEVEL tables."""

    def __init__(self, db: Session):
        self.db = db

    def list_task_types(self) -> list[TaskTypeEntity]:
        return list(self.db.scalars(
            select(TaskTypeEntity).options(selectinload(TaskTypeEntity.levels)).order_by(TaskTypeEntity.id)))

    def find_task_type(self, name: str) -> TaskTypeEntity | None:
        return self.db.scalar(select(TaskTypeEntity).where(TaskTypeEntity.name == name))

    def find_level(self, task_type: str, level_name: str) -> DifficultyLevel | None:
        return self.db.scalar(
            select(DifficultyLevel)
            .join(DifficultyLevel.task_type)
            .where(TaskTypeEntity.name == task_type, DifficultyLevel.level_name == level_name))

    def save(self, entity) -> None:
        self.db.add(entity)
        self.db.flush()
