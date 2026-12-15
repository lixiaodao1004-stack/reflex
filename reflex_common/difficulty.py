"""Difficulty settings for every task (DIFFICULTY_LEVEL table).

The client uses these values to run a task; the server uses the same table
to seed DIFFICULTY_LEVEL so each stored session points at one level.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .enums import Difficulty, TaskType

# Keys used by the tasks (normalised key names, see client InputHandler).
KEY_SPACE = "SPACE"
CHOICE_KEYS = ("F", "J", "D", "K")  # first N keys are used for N choices
KEY_TARGET_PRESENT = "J"
KEY_TARGET_ABSENT = "F"

# A response faster than this is physiologically implausible -> anticipation.
ANTICIPATION_THRESHOLD_MS = 100.0


@dataclass(frozen=True)
class DifficultyConfig:
    task_type: TaskType
    level: Difficulty
    trial_count: int
    practice_trial_count: int
    foreperiod_min_ms: int          # random wait before each stimulus
    foreperiod_max_ms: int
    stimulus_duration_ms: int       # 0 = stimulus stays until response/timeout
    response_window_ms: int         # time allowed to respond after onset
    inter_trial_interval_ms: int
    choice_count: int = 1           # choice reaction only
    distractor_count: int = 0       # visual search only
    no_go_ratio: float = 0.0        # go/no-go only
    target_present_ratio: float = 0.5  # visual search only

    @property
    def level_name(self) -> str:
        return self.level.value

    def to_dict(self) -> dict:
        d = asdict(self)
        d["task_type"] = self.task_type.value
        d["level"] = self.level.value
        return d


def _cfg(task, level, **kw) -> DifficultyConfig:
    return DifficultyConfig(task_type=task, level=level, **kw)


_T, _D = TaskType, Difficulty

DEFAULT_LEVELS: dict[tuple[TaskType, Difficulty], DifficultyConfig] = {
    # ---- Simple reaction: shorter stimulus, wider foreperiod jitter ----
    (_T.SIMPLE_REACTION, _D.EASY): _cfg(
        _T.SIMPLE_REACTION, _D.EASY, trial_count=20, practice_trial_count=3,
        foreperiod_min_ms=1000, foreperiod_max_ms=2000, stimulus_duration_ms=1000,
        response_window_ms=1500, inter_trial_interval_ms=600),
    (_T.SIMPLE_REACTION, _D.MEDIUM): _cfg(
        _T.SIMPLE_REACTION, _D.MEDIUM, trial_count=25, practice_trial_count=3,
        foreperiod_min_ms=800, foreperiod_max_ms=2500, stimulus_duration_ms=600,
        response_window_ms=1200, inter_trial_interval_ms=500),
    (_T.SIMPLE_REACTION, _D.HARD): _cfg(
        _T.SIMPLE_REACTION, _D.HARD, trial_count=30, practice_trial_count=3,
        foreperiod_min_ms=500, foreperiod_max_ms=3000, stimulus_duration_ms=300,
        response_window_ms=1000, inter_trial_interval_ms=400),
    # ---- Choice reaction: more alternatives, shorter window ----
    (_T.CHOICE_REACTION, _D.EASY): _cfg(
        _T.CHOICE_REACTION, _D.EASY, trial_count=20, practice_trial_count=4,
        foreperiod_min_ms=800, foreperiod_max_ms=1600, stimulus_duration_ms=1500,
        response_window_ms=2000, inter_trial_interval_ms=600, choice_count=2),
    (_T.CHOICE_REACTION, _D.MEDIUM): _cfg(
        _T.CHOICE_REACTION, _D.MEDIUM, trial_count=24, practice_trial_count=4,
        foreperiod_min_ms=700, foreperiod_max_ms=1500, stimulus_duration_ms=1000,
        response_window_ms=1500, inter_trial_interval_ms=500, choice_count=3),
    (_T.CHOICE_REACTION, _D.HARD): _cfg(
        _T.CHOICE_REACTION, _D.HARD, trial_count=28, practice_trial_count=4,
        foreperiod_min_ms=600, foreperiod_max_ms=1400, stimulus_duration_ms=600,
        response_window_ms=1200, inter_trial_interval_ms=400, choice_count=4),
    # ---- Visual search: more distractors, shorter window ----
    (_T.VISUAL_SEARCH, _D.EASY): _cfg(
        _T.VISUAL_SEARCH, _D.EASY, trial_count=16, practice_trial_count=3,
        foreperiod_min_ms=600, foreperiod_max_ms=1000, stimulus_duration_ms=0,
        response_window_ms=5000, inter_trial_interval_ms=700, distractor_count=8),
    (_T.VISUAL_SEARCH, _D.MEDIUM): _cfg(
        _T.VISUAL_SEARCH, _D.MEDIUM, trial_count=20, practice_trial_count=3,
        foreperiod_min_ms=600, foreperiod_max_ms=1000, stimulus_duration_ms=0,
        response_window_ms=4500, inter_trial_interval_ms=600, distractor_count=16),
    (_T.VISUAL_SEARCH, _D.HARD): _cfg(
        _T.VISUAL_SEARCH, _D.HARD, trial_count=24, practice_trial_count=3,
        foreperiod_min_ms=600, foreperiod_max_ms=1000, stimulus_duration_ms=0,
        response_window_ms=4000, inter_trial_interval_ms=500, distractor_count=30),
    # ---- Go / No-Go: more no-go trials, shorter stimulus ----
    (_T.GO_NO_GO, _D.EASY): _cfg(
        _T.GO_NO_GO, _D.EASY, trial_count=20, practice_trial_count=4,
        foreperiod_min_ms=800, foreperiod_max_ms=1600, stimulus_duration_ms=800,
        response_window_ms=1000, inter_trial_interval_ms=600, no_go_ratio=0.2),
    (_T.GO_NO_GO, _D.MEDIUM): _cfg(
        _T.GO_NO_GO, _D.MEDIUM, trial_count=30, practice_trial_count=4,
        foreperiod_min_ms=600, foreperiod_max_ms=1400, stimulus_duration_ms=500,
        response_window_ms=800, inter_trial_interval_ms=500, no_go_ratio=0.3),
    (_T.GO_NO_GO, _D.HARD): _cfg(
        _T.GO_NO_GO, _D.HARD, trial_count=40, practice_trial_count=4,
        foreperiod_min_ms=400, foreperiod_max_ms=1200, stimulus_duration_ms=300,
        response_window_ms=600, inter_trial_interval_ms=400, no_go_ratio=0.4),
}


def get_config(task_type: TaskType | str, level: Difficulty | str) -> DifficultyConfig:
    return DEFAULT_LEVELS[(TaskType(task_type), Difficulty(level))]


def choice_keys(n: int) -> tuple[str, ...]:
    if not 2 <= n <= len(CHOICE_KEYS):
        raise ValueError(f"choice_count must be 2..{len(CHOICE_KEYS)}, got {n}")
    return CHOICE_KEYS[:n]


def response_keys_for(config: DifficultyConfig) -> tuple[str, ...]:
    """All keys a task listens to (other keys are ignored)."""
    if config.task_type is TaskType.CHOICE_REACTION:
        return choice_keys(config.choice_count)
    if config.task_type is TaskType.VISUAL_SEARCH:
        return (KEY_TARGET_ABSENT, KEY_TARGET_PRESENT)
    return (KEY_SPACE,)
