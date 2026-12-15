"""TrialRecorder: Observer that writes every scored trial to the local buffer
as soon as it ends, so a crash or dropped connection loses no data."""
from __future__ import annotations

from typing import Protocol

from .task_base import TrialRecord


class TrialSink(Protocol):
    def append_trial(self, session_id: str, record: TrialRecord) -> None: ...


class TrialRecorder:
    def __init__(self, session_id: str, sink: TrialSink):
        self.session_id = session_id
        self.sink = sink
        self.count = 0

    def on_trial_done(self, record: TrialRecord, practice: bool) -> None:
        if practice:            # practice data is never saved
            return
        self.sink.append_trial(self.session_id, record)
        self.count += 1
