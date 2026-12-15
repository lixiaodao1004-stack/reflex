"""Remembers the last login (server URL, username, token) between runs so a
user can keep training offline and sync later."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class SavedLogin:
    server_url: str
    username: str
    user_id: int | None = None
    token: str | None = None


class AuthStore:
    def __init__(self, data_dir: Path):
        self.path = Path(data_dir) / "auth.json"

    def load(self) -> SavedLogin | None:
        try:
            with open(self.path, encoding="utf-8") as f:
                return SavedLogin(**json.load(f))
        except (OSError, ValueError, TypeError):
            return None

    def save(self, login: SavedLogin) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(login), f)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, self.path)

    def forget_token(self) -> None:
        login = self.load()
        if login:
            login.token = None
            self.save(login)
