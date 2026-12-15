"""LocalSessionStore: the client's local buffer.

Layout (one folder per user)::

    <data_dir>/users/<username>/pending/<session-id>.json    waiting for upload
    <data_dir>/users/<username>/rejected/<session-id>.json   refused by the server
    <data_dir>/users/<username>/abandoned/<session-id>.json  app closed mid-test

Each trial is written as soon as it ends (atomic replace + fsync), so neither
a crash nor a dropped connection loses data that was already recorded.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from reflex_common.dtos import SessionDto
from reflex_common.enums import SessionStatus

if TYPE_CHECKING:
    from ..engine.session import TestSession
    from ..engine.task_base import TrialRecord


class LocalSessionStore:
    def __init__(self, base_dir: Path | str):
        self.base = Path(base_dir)
        self.pending_dir = self.base / "pending"
        self.rejected_dir = self.base / "rejected"
        self.abandoned_dir = self.base / "abandoned"
        for d in (self.pending_dir, self.rejected_dir, self.abandoned_dir):
            d.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._cache: dict[str, dict] = {}

    # ------------------------------------------------------------------ paths / io
    def path(self, session_id: str) -> Path:
        return self.pending_dir / f"{session_id}.json"

    def _write(self, path: Path, doc: dict) -> None:
        fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=".json", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(doc, f, ensure_ascii=False, indent=1)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def _read(self, session_id: str) -> dict:
        if session_id in self._cache:
            return self._cache[session_id]
        with open(self.path(session_id), encoding="utf-8") as f:
            return json.load(f)

    # ------------------------------------------------------------------ during a session
    def create(self, session: "TestSession") -> None:
        doc = {
            "id": session.id,
            "task_type": session.config.task_type.value,
            "modality": session.task.modality.value,
            "difficulty": session.config.level.value,
            "started_at": (session.started_at or datetime.now(timezone.utc)).isoformat(),
            "ended_at": None,
            "status": SessionStatus.RUNNING.value,
            "trials": [],
        }
        with self._lock:
            self._cache[session.id] = doc
            self._write(self.path(session.id), doc)

    def append_trial(self, session_id: str, record: "TrialRecord") -> None:
        with self._lock:
            doc = self._read(session_id)
            doc["trials"].append(record.to_dto().model_dump(mode="json"))
            self._cache[session_id] = doc
            self._write(self.path(session_id), doc)

    def finish(self, session_id: str, ended_at: datetime) -> None:
        with self._lock:
            doc = self._read(session_id)
            doc["ended_at"] = ended_at.isoformat()
            doc["status"] = SessionStatus.FINISHED.value
            self._write(self.path(session_id), doc)
            self._cache.pop(session_id, None)

    def discard(self, session_id: str) -> None:
        """Cancelled session: not scored, buffer removed."""
        with self._lock:
            self._cache.pop(session_id, None)
            self.path(session_id).unlink(missing_ok=True)

    # ------------------------------------------------------------------ upload queue
    def list_pending(self) -> list[str]:
        """Finished sessions waiting for upload, oldest first."""
        out = []
        with self._lock:
            for p in sorted(self.pending_dir.glob("*.json"), key=lambda p: p.stat().st_mtime):
                try:
                    with open(p, encoding="utf-8") as f:
                        if json.load(f).get("status") == SessionStatus.FINISHED.value:
                            out.append(p.stem)
                except (OSError, json.JSONDecodeError):
                    continue
        return out

    def pending_count(self) -> int:
        return len(self.list_pending())

    def load(self, session_id: str) -> SessionDto:
        with self._lock:
            doc = dict(self._read(session_id))
        doc["status"] = SessionStatus.FINISHED.value
        doc["client_version"] = doc.get("client_version") or "reflex-client"
        return SessionDto.model_validate(doc)

    def remove(self, session_id: str) -> None:
        """Called after the server confirmed the upload."""
        with self._lock:
            self._cache.pop(session_id, None)
            self.path(session_id).unlink(missing_ok=True)

    def reject(self, session_id: str, reason: str) -> None:
        """Server refused the data (4xx): keep it for inspection, stop retrying."""
        with self._lock:
            src = self.path(session_id)
            if not src.exists():
                return
            with open(src, encoding="utf-8") as f:
                doc = json.load(f)
            doc["rejected_reason"] = reason
            self._write(self.rejected_dir / src.name, doc)
            src.unlink(missing_ok=True)

    def recover_abandoned(self, active_ids: set[str] | None = None) -> int:
        """Move sessions left RUNNING by a crash/close out of the upload queue."""
        active_ids = active_ids or set()
        moved = 0
        with self._lock:
            for p in self.pending_dir.glob("*.json"):
                if p.stem in active_ids:
                    continue
                try:
                    with open(p, encoding="utf-8") as f:
                        status = json.load(f).get("status")
                except (OSError, json.JSONDecodeError):
                    status = None
                if status != SessionStatus.FINISHED.value:
                    shutil.move(str(p), self.abandoned_dir / p.name)
                    moved += 1
            for p in self.pending_dir.glob(".tmp-*"):
                p.unlink(missing_ok=True)
        return moved
