from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Trial


class TrialRepository:
    def __init__(self, db: Session):
        self.db = db

    def save_all(self, trials: list[Trial]) -> None:
        self.db.add_all(trials)
        self.db.flush()

    def find_by_session(self, session_id: str) -> list[Trial]:
        return list(self.db.scalars(
            select(Trial).where(Trial.session_id == session_id).order_by(Trial.trial_number)))
