"""Data transfer objects exchanged between client and server as JSON."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .enums import Difficulty, Modality, SessionStatus, TaskType, TrialOutcome

MAX_TRIALS_PER_SESSION = 500
MAX_ABS_RT_MS = 60_000.0


class _Dto(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=False)


# --------------------------------------------------------------------------- auth
class AuthRequest(_Dto):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=6, max_length=128)


class RegisterRequest(AuthRequest):
    email: str | None = Field(default=None, max_length=254)


class UserDto(_Dto):
    id: int
    username: str
    email: str | None = None
    created_at: datetime


class TokenResponse(_Dto):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserDto


# --------------------------------------------------------------------------- trials / sessions
class TrialDto(_Dto):
    trial_number: int = Field(ge=1)
    stimulus: str = Field(max_length=200)
    stimulus_type: str = Field(max_length=40)
    should_respond: bool
    expected_key: str | None = Field(default=None, max_length=20)
    response_key: str | None = Field(default=None, max_length=20)
    reaction_time_ms: float | None = None
    stimulus_onset_ms: float | None = None   # ms since the session started
    is_correct: bool
    outcome: TrialOutcome
    error_type: str | None = None

    @field_validator("reaction_time_ms")
    @classmethod
    def _rt_range(cls, v):
        if v is not None and abs(v) > MAX_ABS_RT_MS:
            raise ValueError("reaction_time_ms out of range")
        return v


class SessionDto(_Dto):
    """One completed (or cancelled) session, uploaded once at the end."""

    id: UUID                       # client-generated; primary + idempotency key
    task_type: TaskType
    modality: Modality
    difficulty: Difficulty
    started_at: datetime
    ended_at: datetime
    status: SessionStatus = SessionStatus.FINISHED
    trials: list[TrialDto] = Field(default_factory=list, max_length=MAX_TRIALS_PER_SESSION)
    client_version: str | None = None


class ReportDto(_Dto):
    session_id: str
    total_trials: int
    correct_count: int
    accuracy: float
    median_rt_ms: float | None = None
    mean_rt_ms: float | None = None
    sd_rt_ms: float | None = None
    min_rt_ms: float | None = None
    max_rt_ms: float | None = None
    error_count: int = 0
    miss_count: int = 0
    false_alarm_count: int = 0
    anticipation_count: int = 0
    calculated_at: datetime | None = None


class SessionSummaryDto(_Dto):
    id: str
    task_type: TaskType
    modality: Modality
    difficulty: Difficulty
    started_at: datetime
    ended_at: datetime
    status: SessionStatus
    trial_count: int = 0
    report: ReportDto | None = None


class SessionDetailDto(SessionSummaryDto):
    trials: list[TrialDto] = Field(default_factory=list)


class UploadResultDto(_Dto):
    session_id: str
    created: bool                  # False when the session was already stored
    report: ReportDto | None = None


class PageDto(_Dto):
    items: list[SessionSummaryDto]
    total: int
    limit: int
    offset: int


class MetricDelta(_Dto):
    a: float | None = None
    b: float | None = None
    delta: float | None = None
    percent_change: float | None = None
    improved: bool | None = None


class ComparisonDto(_Dto):
    a: SessionSummaryDto
    b: SessionSummaryDto
    same_task: bool
    same_settings: bool
    metrics: dict[str, MetricDelta]
    summary: str


class ProgressPointDto(_Dto):
    session_id: str
    started_at: datetime
    difficulty: Difficulty
    modality: Modality
    median_rt_ms: float | None = None
    mean_rt_ms: float | None = None
    accuracy: float


class ProgressDto(_Dto):
    task_type: TaskType
    points: list[ProgressPointDto]


class TaskOverviewDto(_Dto):
    task_type: TaskType
    session_count: int
    best_median_rt_ms: float | None = None
    latest_median_rt_ms: float | None = None
    mean_accuracy: float | None = None


class DifficultyLevelDto(_Dto):
    id: int
    level_name: Difficulty
    trial_count: int
    stimulus_duration_ms: int
    response_window_ms: int
    distractor_count: int
    no_go_ratio: float
    choice_count: int


class TaskTypeDto(_Dto):
    id: int
    name: TaskType
    display_name: str
    description: str
    levels: list[DifficultyLevelDto]
