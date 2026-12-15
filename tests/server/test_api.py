import json
import uuid

from reflex_common.enums import Difficulty, Modality, TaskType
from reflex_server.demo import simulate_session

from ..conftest import register


def body(dto) -> dict:
    return json.loads(dto.model_dump_json())


# --------------------------------------------------------------------------- auth
def test_register_login_me(client):
    h = register(client, "bob", "hunter22")
    assert client.get("/api/auth/me", headers=h).json()["username"] == "bob"
    r = client.post("/api/auth/login", json={"username": "BOB", "password": "hunter22"})
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"
    assert client.post("/api/auth/login", json={"username": "bob", "password": "wrong-pw"}).status_code == 401


def test_register_duplicate_and_validation(client):
    register(client, "carol")
    assert client.post("/api/auth/register", json={"username": "Carol", "password": "secret123"}).status_code == 409
    assert client.post("/api/auth/register", json={"username": "no spaces!", "password": "secret123"}).status_code == 422
    assert client.post("/api/auth/register", json={"username": "dave", "password": "123"}).status_code == 422


def test_protected_endpoints_need_token(client):
    assert client.get("/api/sessions").status_code == 401
    assert client.get("/api/sessions", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_password_is_hashed(server_app, client):
    register(client, "erin", "plaintext-pw")
    from reflex_server.models import User
    with server_app.state.database.SessionLocal() as s:
        u = s.query(User).filter_by(username="erin").one()
        assert "plaintext-pw" not in u.password_hash and u.password_hash.startswith("scrypt$")


# --------------------------------------------------------------------------- upload
def test_upload_creates_report_and_is_idempotent(client, auth):
    dto = simulate_session(TaskType.GO_NO_GO, Difficulty.MEDIUM, seed=1)
    r1 = client.post("/api/sessions", json=body(dto), headers=auth)
    assert r1.status_code == 201
    rep = r1.json()["report"]
    assert rep["total_trials"] == len(dto.trials)
    # retry after a "lost" response: 200, same report, no duplicate trials
    r2 = client.post("/api/sessions", json=body(dto), headers=auth)
    assert r2.status_code == 200 and r2.json()["created"] is False
    assert r2.json()["report"]["median_rt_ms"] == rep["median_rt_ms"]
    detail = client.get(f"/api/sessions/{dto.id}", headers=auth).json()
    assert len(detail["trials"]) == len(dto.trials)
    assert client.get("/api/sessions", headers=auth).json()["total"] == 1


def test_session_id_of_other_user_conflicts(client, auth):
    dto = simulate_session(TaskType.SIMPLE_REACTION, seed=2)
    assert client.post("/api/sessions", json=body(dto), headers=auth).status_code == 201
    other = register(client, "mallory")
    assert client.post("/api/sessions", json=body(dto), headers=other).status_code == 409


def test_results_are_private(client, auth):
    dto = simulate_session(TaskType.CHOICE_REACTION, seed=3)
    client.post("/api/sessions", json=body(dto), headers=auth)
    other = register(client, "eve")
    assert client.get(f"/api/sessions/{dto.id}", headers=other).status_code == 404
    assert client.get(f"/api/reports/{dto.id}", headers=other).status_code == 404
    assert client.get("/api/sessions", headers=other).json()["total"] == 0


def test_server_rescores_trials(client, auth):
    dto = simulate_session(TaskType.SIMPLE_REACTION, seed=4)
    data = body(dto)
    # Client claims a 40 ms response was a HIT; the server's validator says anticipation.
    data["trials"][0].update(response_key="SPACE", reaction_time_ms=40.0, outcome="HIT", is_correct=True, error_type=None)
    r = client.post("/api/sessions", json=data, headers=auth)
    assert r.status_code == 201
    t0 = client.get(f"/api/sessions/{dto.id}", headers=auth).json()["trials"][0]
    assert t0["outcome"] == "ANTICIPATION" and t0["is_correct"] is False
    assert r.json()["report"]["anticipation_count"] >= 1


def test_upload_validation(client, auth):
    dto = simulate_session(TaskType.SIMPLE_REACTION, seed=5)
    bad = body(dto)
    bad["trials"][1]["trial_number"] = 1                  # duplicate trial number
    assert client.post("/api/sessions", json=bad, headers=auth).status_code == 422
    bad = body(dto)
    bad["ended_at"] = "2000-01-01T00:00:00Z"               # ends before it starts
    assert client.post("/api/sessions", json=bad, headers=auth).status_code == 422
    vs = body(simulate_session(TaskType.VISUAL_SEARCH, seed=6))
    vs["modality"] = Modality.AUDIO.value                  # no audio visual search
    assert client.post("/api/sessions", json=vs, headers=auth).status_code == 422
    bad = body(dto)
    bad["status"] = "RUNNING"                              # only finished sessions upload
    assert client.post("/api/sessions", json=bad, headers=auth).status_code == 422
    bad = body(dto)
    bad["trials"][0]["reaction_time_ms"] = None            # response without RT
    bad["trials"][0]["response_key"] = "SPACE"
    assert client.post("/api/sessions", json=bad, headers=auth).status_code == 422


def test_cancelled_session_has_no_report(client, auth):
    data = body(simulate_session(TaskType.GO_NO_GO, seed=7))
    data["status"] = "CANCELLED"
    data["trials"] = data["trials"][:3]
    r = client.post("/api/sessions", json=data, headers=auth)
    assert r.status_code == 201 and r.json()["report"] is None
    assert client.get(f"/api/reports/{data['id']}", headers=auth).status_code == 404
    assert client.get("/api/sessions", headers=auth).json()["total"] == 0          # hidden by default
    assert client.get("/api/sessions?include_cancelled=true", headers=auth).json()["total"] == 1


# --------------------------------------------------------------------------- history
def _upload_series(client, auth, task, n=4):
    ids = []
    from datetime import datetime, timedelta, timezone
    start = datetime.now(timezone.utc) - timedelta(days=n)
    for i in range(n):
        dto = simulate_session(task, Difficulty.EASY, skill=i / max(1, n - 1), seed=100 + i,
                               started_at=start + timedelta(days=i))
        assert client.post("/api/sessions", json=body(dto), headers=auth).status_code == 201
        ids.append(str(dto.id))
    return ids


def test_history_filter_progress_compare(client, auth):
    ids = _upload_series(client, auth, TaskType.SIMPLE_REACTION, 4)
    _upload_series(client, auth, TaskType.VISUAL_SEARCH, 2)
    page = client.get("/api/sessions?task_type=SIMPLE_REACTION", headers=auth).json()
    assert page["total"] == 4
    assert page["items"][0]["id"] == ids[-1]                     # newest first
    prog = client.get("/api/history/progress?task_type=SIMPLE_REACTION", headers=auth).json()
    assert [p["session_id"] for p in prog["points"]] == ids     # oldest first
    cmp = client.get(f"/api/history/compare?a={ids[-1]}&b={ids[0]}", headers=auth).json()
    assert cmp["a"]["id"] == ids[0] and cmp["b"]["id"] == ids[-1]   # ordered chronologically
    assert cmp["same_task"] and cmp["same_settings"]
    assert "median_rt_ms" in cmp["metrics"] and cmp["summary"]
    assert client.get(f"/api/history/compare?a={ids[0]}&b={ids[0]}", headers=auth).status_code == 422
    ov = {o["task_type"]: o for o in client.get("/api/history/overview", headers=auth).json()}
    assert ov["SIMPLE_REACTION"]["session_count"] == 4 and ov["GO_NO_GO"]["session_count"] == 0


def test_tasks_endpoint_lists_levels(client):
    tasks = client.get("/api/tasks").json()
    assert {t["name"] for t in tasks} == {t.value for t in TaskType}
    assert all(len(t["levels"]) == 3 for t in tasks)


def test_recalculate_reports(server_app, client, auth):
    _upload_series(client, auth, TaskType.GO_NO_GO, 2)
    from reflex_server.services import ReportService
    with server_app.state.database.SessionLocal() as s:
        assert ReportService(s).recalculate_all() == 2


def test_delete_session(client, auth):
    dto = simulate_session(TaskType.SIMPLE_REACTION, seed=9)
    client.post("/api/sessions", json=body(dto), headers=auth)
    assert client.delete(f"/api/sessions/{dto.id}", headers=auth).status_code == 204
    assert client.get(f"/api/sessions/{dto.id}", headers=auth).status_code == 404
    assert client.delete(f"/api/sessions/{uuid.uuid4()}", headers=auth).status_code == 404
