"""Client settings (environment variables override the defaults)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _default_home() -> Path:
    return Path(os.getenv("REFLEX_HOME", Path.home() / ".reflex")).expanduser()


@dataclass
class ClientConfig:
    server_url: str = field(default_factory=lambda: os.getenv("REFLEX_SERVER_URL", "http://127.0.0.1:8000"))
    data_dir: Path = field(default_factory=_default_home)
    # Path to a CA bundle when the server uses a self-signed HTTPS certificate.
    ca_bundle: str | None = field(default_factory=lambda: os.getenv("REFLEX_CA_BUNDLE") or None)
    request_timeout_s: float = 10.0
    # How often waiting sessions are retried (never during a running test).
    sync_interval_s: int = field(default_factory=lambda: int(os.getenv("REFLEX_SYNC_INTERVAL", "30")))
    # Show correct/wrong feedback after every real trial (practice always shows it).
    feedback_in_test: bool = False
    audio_enabled: bool = field(default_factory=lambda: os.getenv("REFLEX_NO_AUDIO", "0") != "1")

    def user_dir(self, username: str) -> Path:
        safe = "".join(c for c in username.lower() if c.isalnum() or c in "_.-") or "user"
        return self.data_dir / "users" / safe
