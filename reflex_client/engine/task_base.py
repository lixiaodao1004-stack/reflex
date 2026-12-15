"""ReactionTask (Strategy), AbstractReactionTask (Template Method) and
TrialListener (Observer)."""
from __future__ import annotations

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, ClassVar, Protocol, final

from reflex_common.difficulty import DifficultyConfig, response_keys_for
from reflex_common.dtos import TrialDto
from reflex_common.enums import Modality, TaskType, TrialOutcome
from reflex_common.validation import DEFAULT_VALIDATOR, ResponseValidator

from .clock import HighResClock, ReactionTimer
from .ports import Scheduler, StimulusPresenter


# --------------------------------------------------------------------------- data
@dataclass
class TrialSpec:
    """What one trial will show, decided before the trial starts."""

    trial_number: int
    stimulus: str                 # stored description, e.g. "GREEN_CIRCLE"
    stimulus_type: str            # category, e.g. "GO" / "NO_GO" / "CHOICE_F"
    should_respond: bool
    expected_key: str | None
    payload: dict[str, Any] = field(default_factory=dict)   # drawing / tone details


@dataclass
class TrialRecord:
    trial_number: int
    stimulus: str
    stimulus_type: str
    should_respond: bool
    expected_key: str | None
    response_key: str | None
    reaction_time_ms: float | None
    stimulus_onset_ms: float | None
    outcome: TrialOutcome

    @property
    def is_correct(self) -> bool:
        return self.outcome.is_correct

    @property
    def error_type(self) -> str | None:
        return self.outcome.error_type

    def to_dto(self) -> TrialDto:
        return TrialDto(
            trial_number=self.trial_number, stimulus=self.stimulus, stimulus_type=self.stimulus_type,
            should_respond=self.should_respond, expected_key=self.expected_key,
            response_key=self.response_key,
            reaction_time_ms=None if self.reaction_time_ms is None else round(self.reaction_time_ms, 3),
            stimulus_onset_ms=None if self.stimulus_onset_ms is None else round(self.stimulus_onset_ms, 3),
            is_correct=self.is_correct, outcome=self.outcome, error_type=self.error_type)

    @classmethod
    def from_dto(cls, d: TrialDto) -> "TrialRecord":
        return cls(d.trial_number, d.stimulus, d.stimulus_type, d.should_respond, d.expected_key,
                   d.response_key, d.reaction_time_ms, d.stimulus_onset_ms, TrialOutcome(d.outcome))


class TrialListener(Protocol):
    """Observer notified after each trial (recorder, progress display...)."""

    def on_trial_done(self, record: TrialRecord, practice: bool) -> None: ...


FEEDBACK_TEXT = {
    TrialOutcome.HIT: ("{rt:.0f} ms", True),
    TrialOutcome.CORRECT_REJECTION: ("Correct - no response needed", True),
    TrialOutcome.WRONG_KEY: ("Wrong key", False),
    TrialOutcome.FALSE_ALARM: ("Should not respond", False),
    TrialOutcome.MISS: ("Too slow", False),
    TrialOutcome.ANTICIPATION: ("Too early", False),
}


# --------------------------------------------------------------------------- strategy interface
class ReactionTask(ABC):
    """Strategy interface: TestSession runs any task the same way."""

    task_type: ClassVar[TaskType]

    @abstractmethod
    def run_trial(self, trial_number: int, practice: bool,
                  on_complete: Callable[[TrialRecord], None]) -> None: ...

    @abstractmethod
    def handle_key(self, key: str, t_ns: int) -> bool: ...

    @abstractmethod
    def get_results(self) -> list[TrialRecord]: ...

    @abstractmethod
    def abort(self) -> None: ...


class _Phase(Enum):
    IDLE = auto()
    WAITING = auto()       # foreperiod: fixation shown, stimulus not yet
    CAPTURING = auto()     # stimulus shown, response window open
    FEEDBACK = auto()      # trial scored, inter-trial interval


@dataclass
class _Run:
    spec: TrialSpec
    practice: bool
    on_complete: Callable[[TrialRecord], None]
    scheduled_onset_ns: int = 0
    onset_ns: int | None = None


# --------------------------------------------------------------------------- template method
class AbstractReactionTask(ReactionTask):
    """Fixes the order of every trial: wait -> present -> capture -> evaluate.

    Subclasses only decide *what* is shown (``build_plan`` / ``present``) and
    *how* a response is scored (``evaluate``); timing is identical for all.
    """

    task_type: ClassVar[TaskType]
    title: ClassVar[str] = ""

    def __init__(self, config: DifficultyConfig, modality: Modality,
                 presenter: StimulusPresenter, scheduler: Scheduler,
                 clock: HighResClock | None = None, rng: random.Random | None = None,
                 validator: ResponseValidator = DEFAULT_VALIDATOR, feedback_in_test: bool = False):
        if config.task_type is not self.task_type:
            raise ValueError(f"{type(self).__name__} cannot run {config.task_type}")
        if modality not in self.task_type.supported_modalities:
            raise ValueError(f"{self.task_type.value} does not support {modality.value} stimuli")
        self.config = config
        self.modality = modality
        self.presenter = presenter
        self.scheduler = scheduler
        self.clock = clock or HighResClock()
        self.timer = ReactionTimer(self.clock)
        self.rng = rng or random.Random()
        self.validator = validator
        self.feedback_in_test = feedback_in_test
        self.response_keys: tuple[str, ...] = response_keys_for(config)
        self._listeners: list[TrialListener] = []
        self._results: list[TrialRecord] = []
        self._plans: dict[bool, list[TrialSpec]] = {}
        self._phase = _Phase.IDLE
        self._run: _Run | None = None
        self._timers: list[Any] = []
        self._time_origin_ns: int | None = None

    # ---- observer management
    def add_listener(self, listener: TrialListener) -> None:
        if listener not in self._listeners:
            self._listeners.append(listener)

    def remove_listener(self, listener: TrialListener) -> None:
        if listener in self._listeners:
            self._listeners.remove(listener)

    def set_time_origin(self, t_ns: int) -> None:
        """Session start, so each trial can store its onset in session time."""
        self._time_origin_ns = t_ns

    @property
    def busy(self) -> bool:
        return self._phase is not _Phase.IDLE

    # ---- hooks for subclasses
    @abstractmethod
    def build_plan(self, count: int) -> list[TrialSpec]:
        """Decide the stimuli for ``count`` trials (balanced and shuffled)."""

    @abstractmethod
    def present(self, spec: TrialSpec) -> None:
        """Show or play the stimulus through ``self.presenter``."""

    @abstractmethod
    def evaluate(self, spec: TrialSpec, key: str | None, rt_ms: float | None) -> TrialOutcome:
        """Score the response."""

    def instructions(self) -> str:
        return self.task_type.description

    def key_legend(self) -> list[tuple[str, str]]:
        return []

    def tone_frequencies(self) -> list[float]:
        """Tones this task may play (pre-generated before the session)."""
        return []

    def tone_duration_ms(self) -> int:
        d = self.config.stimulus_duration_ms or 300
        return max(80, min(d, 300))

    # ---- the template method
    @final
    def run_trial(self, trial_number: int, practice: bool,
                  on_complete: Callable[[TrialRecord], None]) -> None:
        if self._phase is not _Phase.IDLE:
            raise RuntimeError("A trial is already running")
        spec = self._spec_for(trial_number, practice)
        self._run = _Run(spec=spec, practice=practice, on_complete=on_complete)

        # 1. wait: fixation, random foreperiod so the onset cannot be predicted
        self.presenter.clear()
        self.presenter.show_fixation()
        self.presenter.flush()
        foreperiod = self.rng.randint(self.config.foreperiod_min_ms, self.config.foreperiod_max_ms)
        self._run.scheduled_onset_ns = self.clock.now_ns() + foreperiod * 1_000_000
        self.timer.reset()
        self._phase = _Phase.WAITING
        self._later(foreperiod, self._on_onset)

    def _on_onset(self) -> None:
        if self._phase is not _Phase.WAITING or self._run is None:
            return
        # 2. present: draw/play, push to screen, THEN timestamp the onset
        self.present(self._run.spec)
        self.presenter.flush()
        self._run.onset_ns = self.timer.mark_onset()
        self._phase = _Phase.CAPTURING
        # 3. capture: response window (stimulus may disappear earlier)
        dur, window = self.config.stimulus_duration_ms, self.config.response_window_ms
        if self.modality is Modality.VISUAL and 0 < dur < window:
            self._later(dur, self.presenter.hide_stimulus)
        self._later(window, self._on_timeout)

    def handle_key(self, key: str, t_ns: int) -> bool:
        """Called by the InputHandler with the timestamp taken on key-down."""
        if key not in self.response_keys or self._run is None:
            return False
        if self._phase is _Phase.WAITING:
            # Pressed before the stimulus: anticipation (negative RT).
            self._complete(key, ReactionTimer.ms_between(self._run.scheduled_onset_ns, t_ns))
            return True
        if self._phase is _Phase.CAPTURING and self._run.onset_ns is not None:
            self._complete(key, ReactionTimer.ms_between(self._run.onset_ns, t_ns))
            return True
        return False

    def _on_timeout(self) -> None:
        if self._phase is _Phase.CAPTURING:
            self._complete(None, None)

    def _complete(self, key: str | None, rt_ms: float | None) -> None:
        run = self._run
        assert run is not None
        self._cancel_timers()
        self._phase = _Phase.FEEDBACK
        # 4. evaluate
        outcome = self.evaluate(run.spec, key, rt_ms)
        onset_ms = None
        if run.onset_ns is not None and self._time_origin_ns is not None:
            onset_ms = ReactionTimer.ms_between(self._time_origin_ns, run.onset_ns)
        record = TrialRecord(
            trial_number=run.spec.trial_number, stimulus=run.spec.stimulus,
            stimulus_type=run.spec.stimulus_type, should_respond=run.spec.should_respond,
            expected_key=run.spec.expected_key, response_key=key, reaction_time_ms=rt_ms,
            stimulus_onset_ms=onset_ms, outcome=outcome)

        self.presenter.clear()
        show_feedback = run.practice or self.feedback_in_test
        if show_feedback:
            text, positive = FEEDBACK_TEXT[outcome]
            self.presenter.show_feedback(text.format(rt=rt_ms or 0), positive)
        self.presenter.flush()
        if not run.practice:
            self._results.append(record)
        for listener in list(self._listeners):
            listener.on_trial_done(record, run.practice)

        delay = self.config.inter_trial_interval_ms + (700 if show_feedback else 0)
        self._later(delay, lambda: self._finish(record))

    def _finish(self, record: TrialRecord) -> None:
        run = self._run
        self._timers.clear()
        self._phase = _Phase.IDLE
        self._run = None
        self.presenter.clear()
        if run is not None:
            run.on_complete(record)

    def abort(self) -> None:
        self._cancel_timers()
        self._phase = _Phase.IDLE
        self._run = None
        self.presenter.clear()

    def get_results(self) -> list[TrialRecord]:
        return list(self._results)

    # ---- helpers
    def _spec_for(self, trial_number: int, practice: bool) -> TrialSpec:
        total = self.config.practice_trial_count if practice else self.config.trial_count
        if practice not in self._plans:
            self._plans[practice] = self.build_plan(max(total, 1))
        plan = self._plans[practice]
        spec = plan[(trial_number - 1) % len(plan)]
        spec.trial_number = trial_number
        return spec

    def _later(self, ms: int, fn: Callable[[], None]) -> None:
        self._timers.append(self.scheduler.call_later(int(ms), fn))

    def _cancel_timers(self) -> None:
        for handle in self._timers:
            try:
                self.scheduler.cancel(handle)
            except Exception:  # pragma: no cover - already fired
                pass
        self._timers.clear()

    def _balanced(self, values: list, count: int) -> list:
        """Repeat ``values`` evenly up to ``count`` items, then shuffle."""
        out = [values[i % len(values)] for i in range(count)]
        self.rng.shuffle(out)
        return out
