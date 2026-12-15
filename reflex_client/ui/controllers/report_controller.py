from __future__ import annotations

from reflex_common.enums import SessionStatus

from ...engine.session import InvalidSessionAction, TestSession
from ...engine.task_base import TrialRecord
from ...model.app_model import SyncStatus
from ...storage import SyncResult
from ..views.report_view import ReportView
from .base import Controller


def _subtitle(task_type, level, modality, when) -> str:
    return (f"{task_type.display_name} · {level.value.title()} · {modality.value.title()} stimuli"
            f" · {when.astimezone():%Y-%m-%d %H:%M}")


class ReportController(Controller):
    """Shows the local report immediately, uploads the session once, and
    swaps in the server's report when it is confirmed."""

    view: ReportView

    def __init__(self, app, view: ReportView):
        super().__init__(app, view)
        self.session: TestSession | None = None
        view.on_home = lambda: app.navigate("home")
        view.on_history = lambda: app.navigate("history")
        view.on_train_again = lambda: app.navigate("instructions")
        view.on_retry = self.retry

    def on_show(self, session: TestSession | None = None, session_id: str | None = None, **_) -> None:
        if session is not None:
            self.session = session
            self._show_session(session, session.local_report())
            self.model.sync_status.set(SyncStatus("uploading", "Uploading to server…"))
            self._upload(session)
        elif session_id is not None:
            self.session = None
            self._load_saved(session_id)

    # ------------------------------------------------------------------ live session
    def _show_session(self, s: TestSession, report) -> None:
        self.view.show("Session report", _subtitle(s.config.task_type, s.config.level, s.task.modality,
                                                   s.started_at), report, s.results)

    def _upload(self, s: TestSession) -> None:
        if self.app.sync is None:
            return
        try:
            s.begin_upload()
        except InvalidSessionAction:
            return
        self.app.bg.run(lambda: self.app.sync.upload(s.id),
                        on_success=lambda r: self._upload_done(s, r),
                        on_error=lambda e: self._upload_done(s, SyncResult(s.id, "offline", message=str(e))))

    def _upload_done(self, s: TestSession, r: SyncResult) -> None:
        self.app.refresh_pending()
        if s.status is not SessionStatus.UPLOADING:
            return
        if r.ok:
            s.upload_succeeded(r.report)
            self.model.online.set(True)
            self._mark_saved(s, r)
            return
        s.upload_failed(r.message)
        if r.status == "offline":
            self.model.online.set(False)
            self._set(s, SyncStatus("waiting", "Offline \u2014 kept on this computer, will upload later"))
        elif r.status == "auth":
            self.model.needs_login.set(True)
            self._set(s, SyncStatus("auth", "Login expired — log in again to upload"))
        else:
            self._set(s, SyncStatus("rejected", f"Server rejected the session: {r.message}"))

    def _mark_saved(self, s: TestSession, r: SyncResult) -> None:
        self._set(s, SyncStatus("saved", "Saved to server" if r.created else "Already on server"))
        if r.report is not None and self.session is s:
            self._show_session(s, r.report)   # identical numbers, now the stored copy

    def _set(self, s: TestSession, st: SyncStatus) -> None:
        if self.session is s:
            self.model.sync_status.set(st)

    def retry(self) -> None:
        s = self.session
        if s is not None and s.status is SessionStatus.WAITING_TO_UPLOAD:
            self.model.sync_status.set(SyncStatus("uploading", "Uploading to server…"))
            self._upload(s)

    def on_background_saved(self, r: SyncResult) -> None:
        """The periodic sync uploaded a session from the local buffer."""
        s = self.session
        if s is not None and s.id == r.session_id and s.status is SessionStatus.WAITING_TO_UPLOAD:
            s.upload_succeeded(r.report)
            self._mark_saved(s, r)

    # ------------------------------------------------------------------ stored session
    def _load_saved(self, session_id: str) -> None:
        api = self.app.api
        if api is None:
            return
        self.model.sync_status.set(SyncStatus("uploading", "Loading…"))

        def shown(d):
            self.model.task_type.set(d.task_type)
            self.model.difficulty.set(d.difficulty)
            self.model.modality.set(d.modality)
            trials = [TrialRecord.from_dto(t) for t in d.trials]
            self.view.show("Session report", _subtitle(d.task_type, d.difficulty, d.modality, d.started_at),
                           d.report, trials)
            self.model.sync_status.set(SyncStatus("saved", "Stored on server"))

        self.app.bg.run(lambda: api.get_session(session_id), on_success=shown,
                        on_error=lambda e: self.model.sync_status.set(SyncStatus("rejected", self.describe_error(e))))
