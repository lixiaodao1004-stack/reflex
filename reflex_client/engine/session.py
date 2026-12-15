"""TestSession and its states (State pattern, Diagram 6).

    Ready --start--> Practice --practice done--> Running
    Ready --skip practice-------------------->   Running
    Running --user quits--> Cancelled
    Running --last trial completed--> Finished --upload starts--> Uploading
    Uploading --offline--> WaitingToUpload --retry--> Uploading
    Uploading --server confirms--> Saved

Key presses are scored only while Running; uploading is allowed only after
the last trial. Invalid actions raise InvalidSessionAction.
"""
from __future__ import annotations

import uuid
from abc import ABC
from datetime import datetime, timezone
from typing import Callable, Protocol

from reflex_common import __version__
from reflex_common.dtos import ReportDto, SessionDto
from reflex_common.enums import SessionStatus
from reflex_common.statistics import ReportData, SessionStatistics

from .clock import HighResClock
from .recorder import TrialRecorder
from .task_base import AbstractReactionTask, TrialRecord


class InvalidSessionAction(RuntimeError):
    pass


class SessionStore(Protocol):
    def create(self, session: "TestSession") -> None: ...
    def append_trial(self, session_id: str, record: TrialRecord) -> None: ...
    def finish(self, session_id: str, ended_at: datetime) -> None: ...
    def discard(self, session_id: str) -> None: ...


class SessionObserver(Protocol):
    def on_state_changed(self, session: "TestSession", old: SessionStatus, new: SessionStatus) -> None: ...
    def on_progress(self, session: "TestSession", done: int, total: int, practice: bool) -> None: ...


# --------------------------------------------------------------------------- states
class SessionState(ABC):
    status: SessionStatus

    def _deny(self, action: str):
        raise InvalidSessionAction(f"Cannot {action} while the session is {self.status.value}")

    def enter(self, s: "TestSession") -> None:
        """Runs right after the switch, before observers are told."""

    def after_enter(self, s: "TestSession") -> None:
        """Runs after observers were told (used to start trials)."""

    def start(self, s):            self._deny("start practice")
    def skip_practice(self, s):    self._deny("skip practice")
    def begin_trials(self, s):     self._deny("begin the test")
    def on_key(self, s, key, t):   return False      # ignored in most states
    def quit(self, s):             self._deny("quit")
    def begin_upload(self, s):     self._deny("upload")
    def upload_succeeded(self, s, report):  self._deny("confirm an upload")
    def upload_failed(self, s, reason):     self._deny("fail an upload")


class ReadyState(SessionState):
    status = SessionStatus.READY

    def start(self, s):
        if s.task.config.practice_trial_count > 0:
            s._transition(PracticeState())
        else:
            s._transition(RunningState())

    def skip_practice(self, s):
        s._transition(RunningState())

    def quit(self, s):
        s._transition(CancelledState())


class PracticeState(SessionState):
    status = SessionStatus.PRACTICE

    def enter(self, s):
        s.practice_complete = False
        s._practice_done = 0

    def after_enter(self, s):
        s._next_practice_trial()

    def on_key(self, s, key, t):
        return s.task.handle_key(key, t)   # feedback only, never saved

    def begin_trials(self, s):
        if not s.practice_complete:
            self._deny("begin the test before practice is done")
        s._transition(RunningState())

    def skip_practice(self, s):
        s.task.abort()
        s._transition(RunningState())

    def quit(self, s):
        s.task.abort()
        s._transition(CancelledState())


class RunningState(SessionState):
    status = SessionStatus.RUNNING

    def enter(self, s):
        s.started_at = s._now()
        s.t0_ns = s.clock.now_ns()
        s.task.set_time_origin(s.t0_ns)
        if s.store is not None:
            s.store.create(s)
            s.task.add_listener(s.recorder)

    def after_enter(self, s):
        s._next_test_trial()

    def on_key(self, s, key, t):
        return s.task.handle_key(key, t)

    def quit(self, s):
        s.task.abort()
        s._transition(CancelledState())


class FinishedState(SessionState):
    status = SessionStatus.FINISHED

    def enter(self, s):
        s.ended_at = s._now()
        if s.recorder is not None:
            s.task.remove_listener(s.recorder)
        if s.store is not None:
            s.store.finish(s.id, s.ended_at)

    def begin_upload(self, s):
        s._transition(UploadingState())
        return s.to_dto()


class UploadingState(SessionState):
    status = SessionStatus.UPLOADING

    def upload_succeeded(self, s, report):
        s.server_report = report
        s._transition(SavedState())

    def upload_failed(self, s, reason):
        s.last_error = reason
        s._transition(WaitingToUploadState())


class WaitingToUploadState(SessionState):
    """Offline: the session waits in the local buffer and is retried."""

    status = SessionStatus.WAITING_TO_UPLOAD

    def begin_upload(self, s):        # retry
        s._transition(UploadingState())
        return s.to_dto()

    def upload_succeeded(self, s, report):
        # The background sync service uploaded it from the buffer.
        s.server_report = report
        s._transition(SavedState())


class SavedState(SessionState):
    status = SessionStatus.SAVED


class CancelledState(SessionState):
    """A cancelled session is not scored and its buffer file is removed."""

    status = SessionStatus.CANCELLED

    def enter(self, s):
        s.ended_at = s._now()
        if s.recorder is not None:
            s.task.remove_listener(s.recorder)
        if s.store is not None and s.t0_ns is not None:
            s.store.discard(s.id)


# --------------------------------------------------------------------------- context
class TestSession:
    __test__ = False  # not a pytest test class

    def __init__(self, task: AbstractReactionTask, *, store: SessionStore | None = None,
                 clock: HighResClock | None = None, session_id: str | None = None,
                 now: Callable[[], datetime] | None = None):
        self.id = session_id or str(uuid.uuid4())     # idempotency key for upload
        self.task = task
        self.store = store
        self.clock = clock or task.clock
        self._now = now or (lambda: datetime.now(timezone.utc))
        self.recorder = TrialRecorder(self.id, store) if store is not None else None
        self.observers: list[SessionObserver] = []
        self.started_at: datetime | None = None
        self.ended_at: datetime | None = None
        self.t0_ns: int | None = None
        self.practice_complete = False
        self._practice_done = 0
        self.server_report: ReportDto | None = None
        self.last_error: str | None = None
        self._state: SessionState = ReadyState()

    # ---- read-only info
    @property
    def status(self) -> SessionStatus:
        return self._state.status

    @property
    def config(self):
        return self.task.config

    @property
    def trial_total(self) -> int:
        return self.task.config.trial_count

    @property
    def results(self) -> list[TrialRecord]:
        return self.task.get_results()

    def local_report(self) -> ReportData:
        """Same algorithm the server uses (reflex_common.statistics)."""
        return SessionStatistics.compute(self.results)

    # ---- actions (delegated to the current state)
    def start(self) -> None:
        self._state.start(self)

    def skip_practice(self) -> None:
        self._state.skip_practice(self)

    def begin_trials(self) -> None:
        self._state.begin_trials(self)

    def key_pressed(self, key: str, t_ns: int) -> bool:
        return self._state.on_key(self, key, t_ns)

    def quit(self) -> None:
        self._state.quit(self)

    def begin_upload(self) -> SessionDto:
        return self._state.begin_upload(self)

    def upload_succeeded(self, report: ReportDto | None) -> None:
        self._state.upload_succeeded(self, report)

    def upload_failed(self, reason: str) -> None:
        self._state.upload_failed(self, reason)

    # ---- internals used by the states
    def _transition(self, new: SessionState) -> None:
        old = self._state.status
        self._state = new
        new.enter(self)
        for o in list(self.observers):
            o.on_state_changed(self, old, new.status)
        if self._state is new:
            new.after_enter(self)

    def _next_practice_trial(self) -> None:
        total = self.task.config.practice_trial_count
        if self._practice_done >= total:
            self.practice_complete = True
            self._notify_progress(total, total, practice=True)
            return
        self.task.run_trial(self._practice_done + 1, True, self._on_practice_done)

    def _on_practice_done(self, _record: TrialRecord) -> None:
        if self.status is not SessionStatus.PRACTICE:
            return
        self._practice_done += 1
        self._notify_progress(self._practice_done, self.task.config.practice_trial_count, practice=True)
        self._next_practice_trial()

    def _next_test_trial(self) -> None:
        done = len(self.task.get_results())
        self._notify_progress(done, self.trial_total, practice=False)
        if done >= self.trial_total:
            self._transition(FinishedState())
            return
        self.task.run_trial(done + 1, False, self._on_test_trial_done)

    def _on_test_trial_done(self, _record: TrialRecord) -> None:
        if self.status is SessionStatus.RUNNING:
            self._next_test_trial()

    def _notify_progress(self, done: int, total: int, practice: bool) -> None:
        for o in list(self.observers):
            o.on_progress(self, done, total, practice)

    def to_dto(self) -> SessionDto:
        if self.started_at is None or self.ended_at is None:
            raise InvalidSessionAction("Session has not run")
        return SessionDto(
            id=uuid.UUID(self.id), task_type=self.config.task_type, modality=self.task.modality,
            difficulty=self.config.level, started_at=self.started_at, ended_at=self.ended_at,
            status=SessionStatus.FINISHED, trials=[r.to_dto() for r in self.results],
            client_version=f"reflex-client/{__version__}")
