from __future__ import annotations

from statistics import fmean

from sqlalchemy.orm import Session

from reflex_common.dtos import ProgressDto, ProgressPointDto, TaskOverviewDto
from reflex_common.enums import SessionStatus, TaskType

from ..repositories import SessionRepository


class HistoryService:
    """Progress over time and per-task overview for one user."""

    def __init__(self, db: Session):
        self.sessions = SessionRepository(db)

    def progress(self, user_id: int, task_type: TaskType, difficulty: str | None = None,
                 modality: str | None = None, limit: int = 200) -> ProgressDto:
        rows = self.sessions.list_for_user(
            user_id, task_type=task_type.value, level=difficulty, modality=modality,
            status=SessionStatus.FINISHED.value, limit=limit, newest_first=False)
        points = [ProgressPointDto(
            session_id=s.id, started_at=s.started_at, difficulty=s.level_name, modality=s.stimulus_mode,
            median_rt_ms=s.report.median_rt_ms, mean_rt_ms=s.report.mean_rt_ms, accuracy=s.report.accuracy)
            for s in rows if s.report is not None]
        return ProgressDto(task_type=task_type, points=points)

    def overview(self, user_id: int) -> list[TaskOverviewDto]:
        out = []
        for tt in TaskType:
            rows = [s for s in self.sessions.list_for_user(
                user_id, task_type=tt.value, status=SessionStatus.FINISHED.value, limit=10_000)
                if s.report is not None]
            medians = [s.report.median_rt_ms for s in rows if s.report.median_rt_ms is not None]
            out.append(TaskOverviewDto(
                task_type=tt, session_count=len(rows),
                best_median_rt_ms=min(medians) if medians else None,
                latest_median_rt_ms=rows[0].report.median_rt_ms if rows else None,
                mean_accuracy=round(fmean(s.report.accuracy for s in rows), 4) if rows else None))
        return out
