from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import SessionReport


class ReportRepository:
    def __init__(self, db: Session):
        self.db = db

    def find_by_session(self, session_id: str) -> SessionReport | None:
        return self.db.scalar(select(SessionReport).where(SessionReport.session_id == session_id))

    def save(self, report: SessionReport) -> SessionReport:
        self.db.add(report)
        self.db.flush()
        return report
