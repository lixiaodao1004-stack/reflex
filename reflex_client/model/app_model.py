"""AppModel: user and settings, the current session, trials and report."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from reflex_common.enums import Difficulty, Modality, TaskType

from .observable import Observable

if TYPE_CHECKING:
    from ..engine.session import TestSession


@dataclass(frozen=True)
class Progress:
    done: int = 0
    total: int = 0
    practice: bool = False


@dataclass(frozen=True)
class SyncStatus:
    kind: str = "idle"        # idle | local | uploading | saved | waiting | rejected | auth
    message: str = ""


class AppModel:
    def __init__(self) -> None:
        # user and settings
        self.username: Observable[str | None] = Observable(None)
        self.server_url: Observable[str] = Observable("")
        self.online: Observable[bool] = Observable(False)
        self.needs_login: Observable[bool] = Observable(False)
        self.pending_count: Observable[int] = Observable(0)
        self.task_type: Observable[TaskType] = Observable(TaskType.SIMPLE_REACTION)
        self.difficulty: Observable[Difficulty] = Observable(Difficulty.EASY)
        self.modality: Observable[Modality] = Observable(Modality.VISUAL)
        # current session
        self.session: Observable["TestSession | None"] = Observable(None)
        self.progress: Observable[Progress] = Observable(Progress())
        self.sync_status: Observable[SyncStatus] = Observable(SyncStatus())
        # report currently on screen (ReportDto or local ReportData) + its trials
        self.report: Observable[Any] = Observable(None)
        self.overview: Observable[list] = Observable([])
