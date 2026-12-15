from __future__ import annotations

from sqlalchemy.orm import Session

from reflex_common.dtos import ReportDto
from reflex_common.enums import SessionStatus
from reflex_common.statistics import SessionStatistics

from ..database import utcnow
from ..errors import NotFound
from ..models import SessionReport, TestSession
from ..repositories import ReportRepository, SessionRepository, TrialRepository
from .mappers import report_dto


class ReportService:
    """Calculates the post-session report from the stored trials."""

    def __init__(self, db: Session):
        self.db = db
        self.reports = ReportRepository(db)
        self.sessions = SessionRepository(db)
        self.trials = TrialRepository(db)

    def generate(self, session: TestSession) -> SessionReport | None:
        """Create or refresh the report. A cancelled session has no report."""
        if session.status == SessionStatus.CANCELLED.value:
            return None
        stats = SessionStatistics.compute(self.trials.find_by_session(session.id))
        report = self.reports.find_by_session(session.id) or SessionReport(session_id=session.id)
        for key, value in stats.to_dict().items():
            setattr(report, key, value)
        report.calculated_at = utcnow()
        self.reports.save(report)
        return report

    def get_for_user(self, user_id: int, session_id: str) -> ReportDto:
        session = self.sessions.find_for_user(user_id, session_id)
        if session is None:
            raise NotFound("Session not found")
        if session.report is None:
            raise NotFound("This session has no report (it was cancelled)")
        return report_dto(session.report)

    def recalculate_all(self) -> int:
        """Re-score every stored session (e.g. after a scoring-rule change)."""
        from .session_service import rescore_trial
        n = 0
        for session in self.sessions.list_all():
            for t in session.trials:
                rescore_trial(t)
            self.db.flush()
            if self.generate(session) is not None:
                n += 1
        self.db.commit()
        return n
