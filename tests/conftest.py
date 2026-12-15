from __future__ import annotations

import socket
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SECRET = "test-secret-" + "x" * 40


@pytest.fixture
def server_app(tmp_path):
    from reflex_server.config import Settings
    from reflex_server.main import create_app
    return create_app(Settings(database_url=f"sqlite:///{tmp_path}/test.db", jwt_secret=SECRET))


@pytest.fixture
def client(server_app):
    from fastapi.testclient import TestClient
    with TestClient(server_app) as c:
        yield c


def register(client, username="alice", password="secret123"):
    r = client.post("/api/auth/register", json={"username": username, "password": password})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client):
    return register(client)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def live_server(server_app):
    """A real HTTP server in a background thread (for client <-> server tests)."""
    import uvicorn
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(server_app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    t.join(timeout=5)
