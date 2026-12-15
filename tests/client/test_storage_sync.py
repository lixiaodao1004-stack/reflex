import json
import random

from reflex_common.enums import Difficulty, Modality, SessionStatus, TaskType
from reflex_client.engine import TaskFactory, TestSession
from reflex_client.engine.input_handler import normalize_key
from reflex_client.engine.simulation import (FakeClock, ManualScheduler,
                                             RecordingPresenter)
from reflex_client.storage import ApiClient, LocalSessionStore, SyncService


def finished_session(store: LocalSessionStore, seed: int = 0) -> TestSession:
    clock = FakeClock()
    sched = ManualScheduler(clock)
    task = TaskFactory.create(TaskType.SIMPLE_REACTION, Difficulty.EASY, Modality.VISUAL,
                              presenter=RecordingPresenter(), scheduler=sched, clock=clock,
                              rng=random.Random(seed))
    s = TestSession(task, store=store, clock=clock)
    s.skip_practice()
    while s.status is SessionStatus.RUNNING:
        if task._phase.name == "CAPTURING":
            sched.advance(230)
            s.key_pressed("SPACE", clock.now_ns())
        else:
            sched.advance(5)
    return s


def test_store_writes_every_trial_and_recovers_abandoned(tmp_path):
    store = LocalSessionStore(tmp_path)
    s = finished_session(store)
    doc = json.loads(store.path(s.id).read_text())
    assert doc["status"] == "FINISHED" and len(doc["trials"]) == s.trial_total
    # simulate a crash: a RUNNING file left behind
    (store.pending_dir / "crashed.json").write_text(json.dumps({"status": "RUNNING", "trials": []}))
    assert store.recover_abandoned() == 1
    assert (store.abandoned_dir / "crashed.json").exists()
    assert store.list_pending() == [s.id]


def test_sync_offline_then_online_without_duplicates(tmp_path, live_server):
    store = LocalSessionStore(tmp_path)
    s1, s2 = finished_session(store, 1), finished_session(store, 2)

    api = ApiClient(live_server)
    tok = api.register("syncer", "secret123")
    # 1) server unreachable -> data stays in the buffer
    offline = SyncService(store, ApiClient("http://127.0.0.1:9", token=tok.access_token, timeout=1))
    results = offline.sync_all()
    assert results[0].status == "offline"
    assert sorted(store.list_pending()) == sorted([s1.id, s2.id])
    # 2) connection back -> both uploaded, buffer emptied
    sync = SyncService(store, api)
    results = sync.sync_all()
    assert [r.status for r in results] == ["saved", "saved"]
    assert all(r.created and r.report is not None for r in results)
    assert store.list_pending() == []
    # 3) a retried upload of the same session is not duplicated
    again = api.upload_session(s1.to_dto())
    assert again.created is False
    assert api.list_sessions().total == 2
    # local report == server report (same shared statistics code)
    server = api.get_report(s1.id)
    local = s1.local_report()
    assert server.median_rt_ms == local.median_rt_ms and server.accuracy == local.accuracy


def test_sync_paused_during_test(tmp_path, live_server):
    store = LocalSessionStore(tmp_path)
    finished_session(store)
    api = ApiClient(live_server)
    api.register("pauser", "secret123")
    sync = SyncService(store, api)
    sync.pause()
    assert [r.status for r in sync.sync_all()] == ["paused"]
    sync.resume()
    assert [r.status for r in sync.sync_all()] == ["saved"]


def test_expired_login_keeps_data(tmp_path, live_server):
    store = LocalSessionStore(tmp_path)
    finished_session(store)
    sync = SyncService(store, ApiClient(live_server, token="expired"))
    assert sync.sync_all()[0].status == "auth"
    assert len(store.list_pending()) == 1


def test_rejected_session_moves_out_of_queue(tmp_path, live_server):
    store = LocalSessionStore(tmp_path)
    s = finished_session(store)
    doc = json.loads(store.path(s.id).read_text())
    doc["trials"][0]["trial_number"] = 2          # corrupt: duplicate trial number
    store.path(s.id).write_text(json.dumps(doc))
    api = ApiClient(live_server)
    api.register("rejecty", "secret123")
    r = SyncService(store, api).upload(s.id)
    assert r.status == "rejected"
    assert store.list_pending() == [] and (store.rejected_dir / f"{s.id}.json").exists()


def test_normalize_key():
    assert normalize_key("space") == "SPACE"
    assert normalize_key("f") == "F"
    assert normalize_key("Shift_L") is None
