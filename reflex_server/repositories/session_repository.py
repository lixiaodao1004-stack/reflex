from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import DifficultyLevel, TaskTypeEntity, TestSession


class SessionRepository:
    """Every user-facing query takes ``user_id`` so results stay private."""

    def __init__(self, db: Session):
        self.db = db

    def find_by_id(self, session_id: str) -> TestSession | None:
        """Unscoped lookup - only used for the idempotency check on upload."""
        return self.db.get(TestSession, session_id)

    def find_for_user(self, user_id: int, session_id: str) -> TestSession | None:
        return self.db.scalar(
            select(TestSession).where(TestSession.id == session_id, TestSession.user_id == user_id))

    def _filtered(self, user_id: int, task_type: str | None, level: str | None,
                  modality: str | None, status: str | None):
        q = (select(TestSession)
             .join(TestSession.difficulty)
             .join(DifficultyLevel.task_type)
             .where(TestSession.user_id == user_id))
        if task_type:
            q = q.where(TaskTypeEntity.name == task_type)
        if level:
            q = q.where(DifficultyLevel.level_name == level)
        if modality:
            q = q.where(TestSession.stimulus_mode == modality)
        if status:
            q = q.where(TestSession.status == status)
        return q

    def list_for_user(self, user_id: int, *, task_type: str | None = None, level: str | None = None,
                      modality: str | None = None, status: str | None = None,
                      limit: int = 50, offset: int = 0, newest_first: bool = True) -> list[TestSession]:
        q = self._filtered(user_id, task_type, level, modality, status)
        order = TestSession.started_at.desc() if newest_first else TestSession.started_at.asc()
        return list(self.db.scalars(q.order_by(order).limit(limit).offset(offset)).unique())

    def count_for_user(self, user_id: int, *, task_type: str | None = None, level: str | None = None,
                       modality: str | None = None, status: str | None = None) -> int:
        sub = self._filtered(user_id, task_type, level, modality, status).subquery()
        return int(self.db.scalar(select(func.count()).select_from(sub)) or 0)

    def trial_count(self, session_id: str) -> int:
        from ..models import Trial
        return int(self.db.scalar(select(func.count(Trial.id)).where(Trial.session_id == session_id)) or 0)

    def list_all(self) -> list[TestSession]:
        return list(self.db.scalars(select(TestSession)).unique())

    def save(self, session: TestSession) -> TestSession:
        self.db.add(session)
        self.db.flush()
        return session
