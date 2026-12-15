"""Entity -> DTO conversion."""
from __future__ import annotations

from reflex_common.dtos import (ReportDto, SessionDetailDto, SessionSummaryDto,
                                TrialDto, UserDto)

from ..models import SessionReport, TestSession, Trial, User


def user_dto(u: User) -> UserDto:
    return UserDto(id=u.id, username=u.username, email=u.email, created_at=u.created_at)


def report_dto(r: SessionReport | None) -> ReportDto | None:
    if r is None:
        return None
    return ReportDto(
        session_id=r.session_id, total_trials=r.total_trials, correct_count=r.correct_count,
        accuracy=r.accuracy, median_rt_ms=r.median_rt_ms, mean_rt_ms=r.mean_rt_ms,
        sd_rt_ms=r.sd_rt_ms, min_rt_ms=r.min_rt_ms, max_rt_ms=r.max_rt_ms,
        error_count=r.error_count, miss_count=r.miss_count,
        false_alarm_count=r.false_alarm_count, anticipation_count=r.anticipation_count,
        calculated_at=r.calculated_at)


def trial_dto(t: Trial) -> TrialDto:
    return TrialDto(
        trial_number=t.trial_number, stimulus=t.stimulus, stimulus_type=t.stimulus_type,
        should_respond=t.should_respond, expected_key=t.expected_key, response_key=t.response_key,
        reaction_time_ms=t.reaction_time_ms, stimulus_onset_ms=t.stimulus_onset_ms,
        is_correct=t.is_correct, outcome=t.outcome, error_type=t.error_type)


def summary_dto(s: TestSession, trial_count: int | None = None) -> SessionSummaryDto:
    return SessionSummaryDto(
        id=s.id, task_type=s.task_type, modality=s.stimulus_mode, difficulty=s.level_name,
        started_at=s.started_at, ended_at=s.ended_at, status=s.status,
        trial_count=trial_count if trial_count is not None else len(s.trials),
        report=report_dto(s.report))


def detail_dto(s: TestSession) -> SessionDetailDto:
    base = summary_dto(s)
    return SessionDetailDto(**base.model_dump(), trials=[trial_dto(t) for t in s.trials])
