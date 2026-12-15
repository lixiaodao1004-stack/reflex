from __future__ import annotations

from sqlalchemy.orm import Session

from reflex_common.dtos import ComparisonDto, MetricDelta
from reflex_common.statistics import compare_reports

from ..errors import NotFound, ValidationFailed
from ..repositories import SessionRepository
from .mappers import report_dto, summary_dto


class ComparisonService:
    """Compares two of the user's sessions (b relative to a)."""

    def __init__(self, db: Session):
        self.sessions = SessionRepository(db)

    def compare(self, user_id: int, a_id: str, b_id: str) -> ComparisonDto:
        if a_id == b_id:
            raise ValidationFailed("Choose two different sessions")
        a = self.sessions.find_for_user(user_id, a_id)
        b = self.sessions.find_for_user(user_id, b_id)
        if a is None or b is None:
            raise NotFound("Session not found")
        if a.report is None or b.report is None:
            raise ValidationFailed("Both sessions need a report (cancelled sessions cannot be compared)")
        # Order chronologically so 'b' is always the later session.
        if b.started_at < a.started_at:
            a, b = b, a
        metrics = compare_reports(report_dto(a.report).model_dump(), report_dto(b.report).model_dump())
        same_task = a.task_type == b.task_type
        same_settings = same_task and a.level_name == b.level_name and a.stimulus_mode == b.stimulus_mode
        return ComparisonDto(
            a=summary_dto(a), b=summary_dto(b), same_task=same_task, same_settings=same_settings,
            metrics={k: MetricDelta(**v) for k, v in metrics.items()},
            summary=self._summary(metrics, same_task, same_settings))

    @staticmethod
    def _summary(m: dict, same_task: bool, same_settings: bool) -> str:
        parts = []
        rt = m["median_rt_ms"]
        if rt["delta"] is not None:
            if rt["delta"] < 0:
                parts.append(f"Median reaction time improved by {abs(rt['delta']):.0f} ms")
            elif rt["delta"] > 0:
                parts.append(f"Median reaction time was {rt['delta']:.0f} ms slower")
            else:
                parts.append("Median reaction time was unchanged")
        acc = m["accuracy"]
        if acc["delta"] is not None and acc["delta"] != 0:
            word = "rose" if acc["delta"] > 0 else "fell"
            parts.append(f"accuracy {word} by {abs(acc['delta']) * 100:.1f} points")
        text = "; ".join(parts) + "." if parts else "Not enough data to compare."
        if not same_task:
            text += " Note: the sessions are different tasks."
        elif not same_settings:
            text += " Note: difficulty or stimulus type differ."
        return text
