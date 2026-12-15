import random

import pytest

from reflex_common.enums import (Difficulty, Modality, SessionStatus, TaskType,
                                 TrialOutcome)
from reflex_client.engine import (InvalidSessionAction, TaskFactory,
                                  TestSession)
from reflex_client.engine.simulation import (FakeClock, ManualScheduler,
                                             RecordingPresenter)
from reflex_client.engine.tasks import (ChoiceReactionTask, GoNoGoTask,
                                        SimpleReactionTask, VisualSearchTask)
from reflex_client.storage import LocalSessionStore


class Rig:
    def __init__(self, task_type=TaskType.SIMPLE_REACTION, level=Difficulty.EASY,
                 modality=Modality.VISUAL, store=None, seed=0):
        self.clock = FakeClock()
        self.sched = ManualScheduler(self.clock)
        self.pres = RecordingPresenter()
        self.task = TaskFactory.create(task_type, level, modality, presenter=self.pres,
                                       scheduler=self.sched, clock=self.clock, rng=random.Random(seed))
        self.session = TestSession(self.task, store=store, clock=self.clock)
        self.states = []
        rig = self

        class Obs:
            def on_state_changed(self, s, old, new): rig.states.append(new)
            def on_progress(self, *a): pass
        self.session.observers.append(Obs())

    def wait_for_stimulus(self):
        for _ in range(100_000):
            if self.task._phase.name == "CAPTURING":
                return self.task._run.spec
            self.sched.advance(1)
        raise AssertionError("stimulus never appeared")

    def press(self, key, after_ms=0):
        self.sched.advance(after_ms)
        return self.session.key_pressed(key, self.clock.now_ns())

    def play(self, rt_ms=250, respond=lambda spec: spec.expected_key):
        def active():
            st = self.session.status
            return st is SessionStatus.RUNNING or (st is SessionStatus.PRACTICE and not self.session.practice_complete)
        while active():
            spec = self.wait_for_stimulus()
            key = respond(spec)
            if key:
                self.press(key, rt_ms)
            else:
                self.sched.advance(self.task.config.response_window_ms + 1)
            while self.task.busy and self.task._phase.name != "WAITING":
                self.sched.advance(1)


def test_factory_returns_the_right_strategy():
    expected = {TaskType.SIMPLE_REACTION: SimpleReactionTask, TaskType.CHOICE_REACTION: ChoiceReactionTask,
                TaskType.VISUAL_SEARCH: VisualSearchTask, TaskType.GO_NO_GO: GoNoGoTask}
    for tt, cls in expected.items():
        assert type(Rig(tt).task) is cls


def test_visual_search_has_no_audio_version():
    with pytest.raises(ValueError):
        Rig(TaskType.VISUAL_SEARCH, modality=Modality.AUDIO)


def test_template_order_and_exact_reaction_time():
    rig = Rig()
    rig.session.skip_practice()
    spec = rig.wait_for_stimulus()
    calls = [c[0] for c in rig.pres.calls]
    assert calls[:3] == ["clear", "fixation", "shape"]   # wait -> present
    rig.press(spec.expected_key, 237)
    rec = rig.task.get_results()[0]
    assert rec.outcome is TrialOutcome.HIT
    assert rec.reaction_time_ms == pytest.approx(237.0)
    assert rec.stimulus_onset_ms is not None and rec.stimulus_onset_ms > 0


def test_press_before_stimulus_is_anticipation():
    rig = Rig()
    rig.session.skip_practice()
    rig.sched.advance(200)                       # still in the foreperiod (>= 1000 ms)
    assert rig.press("SPACE")
    rec = rig.task.get_results()[0]
    assert rec.outcome is TrialOutcome.ANTICIPATION and rec.reaction_time_ms < 0
    assert ("shape", "circle", "#F5C518") not in rig.pres.calls   # stimulus never shown


def test_timeout_is_a_miss_and_other_keys_are_ignored():
    rig = Rig()
    rig.session.skip_practice()
    rig.wait_for_stimulus()
    assert rig.press("Q") is False               # not a response key
    rig.sched.advance(rig.task.config.response_window_ms + 5)
    rec = rig.task.get_results()[0]
    assert rec.outcome is TrialOutcome.MISS and rec.response_key is None


def test_stimulus_is_hidden_after_its_duration():
    rig = Rig()
    rig.session.skip_practice()
    rig.wait_for_stimulus()
    assert rig.pres.stimulus_visible
    rig.sched.advance(rig.task.config.stimulus_duration_ms + 1)
    assert not rig.pres.stimulus_visible
    assert rig.task._phase.name == "CAPTURING"   # response window still open


def test_go_no_go_scoring():
    rig = Rig(TaskType.GO_NO_GO, Difficulty.HARD)
    plan = rig.task.build_plan(40)
    assert sum(not s.should_respond for s in plan) == 16          # 40% no-go
    rig.session.skip_practice()
    rig.play(respond=lambda spec: "SPACE")                        # always press
    outcomes = {r.outcome for r in rig.task.get_results()}
    assert outcomes == {TrialOutcome.HIT, TrialOutcome.FALSE_ALARM}
    assert rig.session.status is SessionStatus.FINISHED


def test_choice_wrong_key():
    rig = Rig(TaskType.CHOICE_REACTION, Difficulty.HARD)
    assert rig.task.response_keys == ("F", "J", "D", "K")
    rig.session.skip_practice()
    spec = rig.wait_for_stimulus()
    wrong = next(k for k in rig.task.response_keys if k != spec.expected_key)
    rig.press(wrong, 300)
    assert rig.task.get_results()[0].outcome is TrialOutcome.WRONG_KEY


def test_visual_search_plan_is_balanced():
    rig = Rig(TaskType.VISUAL_SEARCH, Difficulty.MEDIUM)
    plan = rig.task.build_plan(20)
    present = [s for s in plan if s.stimulus_type == "TARGET_PRESENT"]
    assert len(present) == 10
    assert all(len(s.payload["items"]) == 17 for s in plan)
    assert all(sum(i.letter == "T" for i in s.payload["items"]) == 1 for s in present)


def test_practice_is_not_saved_and_state_flow(tmp_path):
    store = LocalSessionStore(tmp_path)
    rig = Rig(store=store)
    rig.session.start()
    assert rig.session.status is SessionStatus.PRACTICE
    with pytest.raises(InvalidSessionAction):
        rig.session.begin_trials()                  # practice not done yet
    rig.play()
    assert rig.session.practice_complete and rig.task.get_results() == []
    assert store.list_pending() == []               # nothing written during practice
    rig.session.begin_trials()
    with pytest.raises(InvalidSessionAction):
        rig.session.begin_upload()                  # cannot upload before the last trial
    rig.play()
    assert rig.states == [SessionStatus.PRACTICE, SessionStatus.RUNNING, SessionStatus.FINISHED]
    assert store.list_pending() == [rig.session.id]
    dto = store.load(rig.session.id)
    assert len(dto.trials) == rig.task.config.trial_count
    assert rig.session.local_report().accuracy == 1.0


def test_quit_cancels_and_discards_buffer(tmp_path):
    store = LocalSessionStore(tmp_path)
    rig = Rig(store=store)
    rig.session.skip_practice()
    spec = rig.wait_for_stimulus()
    rig.press(spec.expected_key, 200)
    assert store.path(rig.session.id).exists()       # trial already on disk
    rig.session.quit()
    assert rig.session.status is SessionStatus.CANCELLED
    assert not store.path(rig.session.id).exists()
    with pytest.raises(InvalidSessionAction):
        rig.session.begin_upload()


def test_upload_states():
    rig = Rig()
    rig.session.skip_practice()
    rig.play()
    rig.session.begin_upload()
    assert rig.session.status is SessionStatus.UPLOADING
    rig.session.upload_failed("offline")
    assert rig.session.status is SessionStatus.WAITING_TO_UPLOAD
    rig.session.begin_upload()                       # retry
    rig.session.upload_succeeded(None)
    assert rig.session.status is SessionStatus.SAVED


def test_keys_ignored_outside_running():
    rig = Rig()
    assert rig.session.key_pressed("SPACE", rig.clock.now_ns()) is False   # READY
