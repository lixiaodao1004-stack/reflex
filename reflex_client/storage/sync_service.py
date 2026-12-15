"""SyncService: uploads finished sessions from the local buffer.

* success          -> server stored it (201) or already had it (200): delete the file
* network failure  -> keep the file, retry when the connection returns
* 401              -> keep the file, user must log in again
* other 4xx        -> move to rejected/, stop retrying

The service is paused while a test is running, so no network traffic can
happen during trials.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

from reflex_common.dtos import ReportDto

from .api_client import ApiClient, ApiError, AuthExpired, NetworkError
from .local_store import LocalSessionStore

log = logging.getLogger("reflex.client.sync")


@dataclass
class SyncResult:
    session_id: str
    status: str                    # "saved" | "offline" | "auth" | "rejected" | "paused"
    created: bool = False
    report: ReportDto | None = None
    message: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "saved"


class SyncService:
    def __init__(self, store: LocalSessionStore, api: ApiClient):
        self.store = store
        self.api = api
        self._paused = threading.Event()
        self._lock = threading.Lock()

    # Called by the session controller around Practice/Running.
    def pause(self) -> None:
        self._paused.set()

    def resume(self) -> None:
        self._paused.clear()

    @property
    def paused(self) -> bool:
        return self._paused.is_set()

    def upload(self, session_id: str) -> SyncResult:
        with self._lock:
            if session_id not in self.store.list_pending():
                return SyncResult(session_id, "saved", message="already uploaded")
            dto = self.store.load(session_id)
            try:
                result = self.api.upload_session(dto)
            except NetworkError as e:
                return SyncResult(session_id, "offline", message=str(e))
            except AuthExpired as e:
                return SyncResult(session_id, "auth", message=e.detail)
            except ApiError as e:
                log.warning("server rejected session %s: %s", session_id, e)
                self.store.reject(session_id, e.detail)
                return SyncResult(session_id, "rejected", message=e.detail)
            self.store.remove(session_id)
            return SyncResult(session_id, "saved", created=result.created, report=result.report,
                              message="saved" if result.created else "already on server")

    def sync_all(self) -> list[SyncResult]:
        """Upload every waiting session; stop at the first connectivity problem."""
        results: list[SyncResult] = []
        for sid in self.store.list_pending():
            if self.paused:
                results.append(SyncResult(sid, "paused"))
                break
            r = self.upload(sid)
            results.append(r)
            if r.status in ("offline", "auth"):
                break
        return results
