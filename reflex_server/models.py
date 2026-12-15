"""ORM entities: the six tables of the ER diagram (Diagram 8).

USER 1--N SESSION N--1 DIFFICULTY_LEVEL N--1 TASK_TYPE
SESSION 1--N TRIAL, SESSION 1--0..1 SESSION_REPORT
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (Boolean, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base, UTCDateTime, utcnow


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column("user_id", Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(254), unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)

    sessions: Mapped[list["TestSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class TaskTypeEntity(Base):
    __tablename__ = "task_types"

    id: Mapped[int] = mapped_column("task_type_id", Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")

    levels: Mapped[list["DifficultyLevel"]] = relationship(back_populates="task_type", order_by="DifficultyLevel.id")


class DifficultyLevel(Base):
    __tablename__ = "difficulty_levels"
    __table_args__ = (UniqueConstraint("task_type_id", "level_name", name="uq_level_per_task"),)

    id: Mapped[int] = mapped_column("difficulty_id", Integer, primary_key=True, autoincrement=True)
    task_type_id: Mapped[int] = mapped_column(ForeignKey("task_types.task_type_id"), nullable=False)
    level_name: Mapped[str] = mapped_column(String(20), nullable=False)
    trial_count: Mapped[int] = mapped_column(Integer, nullable=False)
    stimulus_duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    response_window_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    distractor_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    no_go_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    choice_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    task_type: Mapped[TaskTypeEntity] = relationship(back_populates="levels")


class TestSession(Base):
    __tablename__ = "sessions"
    __test__ = False  # not a pytest test class

    # Client-generated UUID: primary key AND idempotency key.
    id: Mapped[str] = mapped_column("session_id", String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    difficulty_id: Mapped[int] = mapped_column(ForeignKey("difficulty_levels.difficulty_id"), nullable=False)
    stimulus_mode: Mapped[str] = mapped_column(String(10), nullable=False)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)
    ended_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    client_version: Mapped[str | None] = mapped_column(String(40), nullable=True)

    user: Mapped[User] = relationship(back_populates="sessions")
    difficulty: Mapped[DifficultyLevel] = relationship(lazy="joined")
    trials: Mapped[list["Trial"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="Trial.trial_number")
    report: Mapped["SessionReport | None"] = relationship(
        back_populates="session", cascade="all, delete-orphan", uselist=False, lazy="joined")

    @property
    def task_type(self) -> str:
        return self.difficulty.task_type.name

    @property
    def level_name(self) -> str:
        return self.difficulty.level_name


class Trial(Base):
    __tablename__ = "trials"
    # (session_id, trial_number) is unique, so a trial cannot be stored twice.
    __table_args__ = (UniqueConstraint("session_id", "trial_number", name="uq_trial_per_session"),)

    id: Mapped[int] = mapped_column("trial_id", Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.session_id", ondelete="CASCADE"), nullable=False, index=True)
    trial_number: Mapped[int] = mapped_column(Integer, nullable=False)
    stimulus: Mapped[str] = mapped_column(String(200), nullable=False)
    stimulus_type: Mapped[str] = mapped_column(String(40), nullable=False)
    should_respond: Mapped[bool] = mapped_column(Boolean, nullable=False)
    expected_key: Mapped[str | None] = mapped_column(String(20), nullable=True)
    response_key: Mapped[str | None] = mapped_column(String(20), nullable=True)
    reaction_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    stimulus_onset_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)
    error_type: Mapped[str | None] = mapped_column(String(20), nullable=True)

    session: Mapped[TestSession] = relationship(back_populates="trials")


class SessionReport(Base):
    __tablename__ = "session_reports"

    id: Mapped[int] = mapped_column("report_id", Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("sessions.session_id", ondelete="CASCADE"), unique=True, nullable=False)
    total_trials: Mapped[int] = mapped_column(Integer, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False)
    accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    median_rt_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    mean_rt_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    sd_rt_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    min_rt_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_rt_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    miss_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    false_alarm_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    anticipation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    calculated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)

    session: Mapped[TestSession] = relationship(back_populates="report")
