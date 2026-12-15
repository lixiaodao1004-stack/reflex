from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from reflex_common.dtos import (PageDto, SessionDetailDto, SessionDto,
                                UploadResultDto)
from reflex_common.enums import SessionStatus, TaskType
from reflex_common.validation import DEFAULT_VALIDATOR

from ..database import utcnow
from ..errors import Conflict, NotFound, ValidationFailed
from ..models import TestSession, Trial
from ..repositories import SessionRepository, TaskRepository, TrialRepository
from .mappers import detail_dto, report_dto, summary_dto
from .report_service import ReportService

log = logging.getLogger("reflex.server.sessions")

UPLOADABLE = {SessionStatus.FINISHED, SessionStatus.CANCELLED}


def rescore_trial(t: Trial) -> bool:
    """Re-derive outcome / is_correct / error_type from the raw fields.
    Returns True if the stored values changed."""
    outcome = DEFAULT_VALIDATOR.classify(t.should_respond, t.expected_key, t.response_key, t.reaction_time_ms)
    changed = t.outcome != outcome.value
    t.outcome = outcome.value
    t.is_correct = outcome.is_correct
    t.error_type = outcome.error_type
    return changed


class SessionService:
    def __init__(self, db: Session):
        self.db = db
        self.sessions = SessionRepository(db)
        self.trials = TrialRepository(db)
        self.tasks = TaskRepository(db)
        self.reports = ReportService(db)

    # ------------------------------------------------------------------ upload
    def upload(self, user_id: int, dto: SessionDto) -> UploadResultDto:
        """Idempotent save: the client-generated session id is the key.

        * id already stored for this user -> return the stored result (created=False)
        * id stored for a different user  -> Conflict
        * new id                          -> validate, save trials, calculate report
        """
        sid = str(dto.id)
        existing = self.sessions.find_by_id(sid)
        if existing is not None:
            return self._existing_result(existing, user_id)

        level = self._validate(dto)
        session = TestSession(
            id=sid, user_id=user_id, difficulty_id=level.id, stimulus_mode=dto.modality.value,
            started_at=dto.started_at, ended_at=dto.ended_at, status=dto.status.value,
            uploaded_at=utcnow(), client_version=dto.client_version)
        trials = [Trial(
            session_id=sid, trial_number=t.trial_number, stimulus=t.stimulus,
            stimulus_type=t.stimulus_type, should_respond=t.should_respond,
            expected_key=t.expected_key, response_key=t.response_key,
            reaction_time_ms=t.reaction_time_ms, stimulus_onset_ms=t.stimulus_onset_ms,
            is_correct=t.is_correct, outcome=t.outcome.value, error_type=t.error_type,
        ) for t in dto.trials]
        rescored = sum(rescore_trial(t) for t in trials)
        if rescored:
            log.info("session %s: server re-scored %d trial(s)", sid, rescored)

        try:
            self.sessions.save(session)
            self.trials.save_all(trials)
            report = self.reports.generate(session)
            self.db.commit()
        except IntegrityError:
            # Two uploads of the same session raced; the other one won.
            self.db.rollback()
            existing = self.sessions.find_by_id(sid)
            if existing is None:
                raise
            return self._existing_result(existing, user_id)

        return UploadResultDto(session_id=sid, created=True, report=report_dto(report))

    def _existing_result(self, existing: TestSession, user_id: int) -> UploadResultDto:
        if existing.user_id != user_id:
            raise Conflict("This session id belongs to another account")
        return UploadResultDto(session_id=existing.id, created=False, report=report_dto(existing.report))

    def _validate(self, dto: SessionDto):
        if dto.status not in UPLOADABLE:
            raise ValidationFailed("Only finished or cancelled sessions can be uploaded")
        if dto.ended_at < dto.started_at:
            raise ValidationFailed("ended_at is before started_at")
        if dto.started_at > utcnow() + timedelta(days=1):
            raise ValidationFailed("started_at is in the future")
        if dto.modality not in TaskType(dto.task_type).supported_modalities:
            raise ValidationFailed(f"{dto.task_type.value} does not support {dto.modality.value} stimuli")
        if dto.status is SessionStatus.FINISHED and not dto.trials:
            raise ValidationFailed("A finished session must contain trials")
        numbers = [t.trial_number for t in dto.trials]
        if sorted(numbers) != list(range(1, len(numbers) + 1)):
            raise ValidationFailed("trial_number values must be unique and numbered 1..N")
        for t in dto.trials:
            if t.response_key is None and t.reaction_time_ms is not None:
                raise ValidationFailed(f"trial {t.trial_number}: reaction time without a response")
            if t.response_key is not None and t.reaction_time_ms is None:
                raise ValidationFailed(f"trial {t.trial_number}: response without a reaction time")
        level = self.tasks.find_level(dto.task_type.value, dto.difficulty.value)
        if level is None:
            raise ValidationFailed("Unknown task type / difficulty combination")
        return level

    # ------------------------------------------------------------------ queries
    def get_detail(self, user_id: int, session_id: str) -> SessionDetailDto:
        s = self.sessions.find_for_user(user_id, session_id)
        if s is None:
            raise NotFound("Session not found")
        return detail_dto(s)

    def list(self, user_id: int, *, task_type=None, difficulty=None, modality=None,
             include_cancelled: bool = False, limit: int = 50, offset: int = 0) -> PageDto:
        status = None if include_cancelled else SessionStatus.FINISHED.value
        kw = dict(task_type=task_type, level=difficulty, modality=modality, status=status)
        items = self.sessions.list_for_user(user_id, limit=limit, offset=offset, **kw)
        total = self.sessions.count_for_user(user_id, **kw)
        return PageDto(
            items=[summary_dto(s, self.sessions.trial_count(s.id)) for s in items],
            total=total, limit=limit, offset=offset)

    def delete(self, user_id: int, session_id: str) -> None:
        s = self.sessions.find_for_user(user_id, session_id)
        if s is None:
            raise NotFound("Session not found")
        self.db.delete(s)
        self.db.commit()
