"""Opens the real Tk window (skipped when there is no display), logs in
against a live server, runs a short session with generated key presses and
checks that it was uploaded."""
import dataclasses
import time

import pytest

tk = pytest.importorskip("tkinter")


@pytest.fixture
def root():
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("no display available")
    r.withdraw()
    yield r


def pump(root, cond, timeout=20.0):
    end = time.time() + timeout
    while time.time() < end:
        root.update()
        if cond():
            return True
        time.sleep(0.005)
    return False


def test_full_session_through_the_ui(root, live_server, tmp_path, monkeypatch):
    from reflex_common import difficulty as D
    from reflex_common.enums import Difficulty, Modality, SessionStatus, TaskType
    from reflex_client.config import ClientConfig
    from reflex_client.ui.app import ReflexApp

    key = (TaskType.SIMPLE_REACTION, Difficulty.EASY)
    short = dataclasses.replace(D.DEFAULT_LEVELS[key], trial_count=3, practice_trial_count=1,
                                foreperiod_min_ms=200, foreperiod_max_ms=300, inter_trial_interval_ms=100)
    monkeypatch.setitem(D.DEFAULT_LEVELS, key, short)

    app = ReflexApp(ClientConfig(server_url=live_server, data_dir=tmp_path, audio_enabled=False,
                                 sync_interval_s=3600), root=root)
    root.deiconify()
    app.navigate("login")
    app.controllers["login"].register(live_server, "uiuser", "secret123", "", True)
    assert pump(root, lambda: app.current == "home")
    assert app.model.online.get()

    app.navigate("setup", task=TaskType.SIMPLE_REACTION)
    app.controllers["setup"].continue_(Difficulty.EASY, Modality.VISUAL)
    assert app.current == "instructions"
    app.navigate("runner", practice=True)
    session = app.model.session.get()
    canvas = app.views["runner"].canvas

    def respond_until(cond):
        def step():
            if session.task._phase.name == "CAPTURING" and not getattr(session.task._run, "_hit", False):
                session.task._run._hit = True
                root.after(150, lambda: canvas.event_generate("<KeyPress>", keysym="space", when="tail"))
            return cond()
        return pump(root, step, timeout=30)

    assert respond_until(lambda: app.views["runner"].overlay_visible)
    canvas.event_generate("<KeyPress>", keysym="Return", when="tail")
    assert respond_until(lambda: app.current == "report")
    assert pump(root, lambda: session.status is SessionStatus.SAVED)
    assert len(session.results) == 3
    assert app.store.list_pending() == []
    assert app.model.sync_status.get().kind == "saved"
    app.navigate("history")
    assert pump(root, lambda: len(app.views["history"].table.get_children()) == 1)
    app.close()
