from dataclasses import dataclass

import pytest

from reflex_common.difficulty import DEFAULT_LEVELS, response_keys_for
from reflex_common.enums import Difficulty, TaskType, TrialOutcome
from reflex_common.statistics import SessionStatistics, compare_reports
from reflex_common.validation import ResponseValidator

V = ResponseValidator()


@pytest.mark.parametrize("should, expected, key, rt, outcome", [
    (True, "SPACE", "SPACE", 250.0, TrialOutcome.HIT),
    (True, "SPACE", "SPACE", 99.9, TrialOutcome.ANTICIPATION),      # faster than 100 ms
    (True, "SPACE", "SPACE", -120.0, TrialOutcome.ANTICIPATION),    # before the stimulus
    (True, "SPACE", None, None, TrialOutcome.MISS),                 # timeout / omission
    (True, "F", "J", 400.0, TrialOutcome.WRONG_KEY),
    (False, None, None, None, TrialOutcome.CORRECT_REJECTION),
    (False, None, "SPACE", 300.0, TrialOutcome.FALSE_ALARM),
    (False, None, "SPACE", 50.0, TrialOutcome.ANTICIPATION),
    (True, "SPACE", "SPACE", 100.0, TrialOutcome.HIT),              # boundary: exactly 100 ms is valid
])
def test_classify(should, expected, key, rt, outcome):
    assert V.classify(should, expected, key, rt) is outcome


def test_outcome_flags():
    assert TrialOutcome.HIT.is_correct and TrialOutcome.HIT.error_type is None
    assert TrialOutcome.CORRECT_REJECTION.is_correct
    assert TrialOutcome.MISS.error_type == "MISS"


@dataclass
class T:
    outcome: TrialOutcome
    reaction_time_ms: float | None


def test_statistics_use_only_hits():
    trials = [T(TrialOutcome.HIT, 200), T(TrialOutcome.HIT, 300), T(TrialOutcome.HIT, 400),
              T(TrialOutcome.ANTICIPATION, 50), T(TrialOutcome.MISS, None),
              T(TrialOutcome.FALSE_ALARM, 250), T(TrialOutcome.CORRECT_REJECTION, None),
              T(TrialOutcome.WRONG_KEY, 500)]
    r = SessionStatistics.compute(trials)
    assert r.total_trials == 8
    assert r.correct_count == 4
    assert r.accuracy == 0.5
    assert r.median_rt_ms == 300.0
    assert r.mean_rt_ms == 300.0
    assert r.sd_rt_ms == 100.0
    assert (r.min_rt_ms, r.max_rt_ms) == (200.0, 400.0)
    assert (r.error_count, r.miss_count, r.false_alarm_count, r.anticipation_count) == (1, 1, 1, 1)
    assert r.total_errors == 4


def test_statistics_empty_and_single():
    assert SessionStatistics.compute([]).median_rt_ms is None
    one = SessionStatistics.compute([T(TrialOutcome.HIT, 321.0)])
    assert one.median_rt_ms == 321.0 and one.sd_rt_ms is None


def test_compare_reports_direction():
    a = {"median_rt_ms": 300.0, "mean_rt_ms": 310.0, "sd_rt_ms": 40.0, "accuracy": 0.9,
         "anticipation_count": 2, "miss_count": 1, "false_alarm_count": 0, "error_count": 0}
    b = dict(a, median_rt_ms=270.0, accuracy=0.95, miss_count=3)
    m = compare_reports(a, b)
    assert m["median_rt_ms"]["delta"] == -30.0 and m["median_rt_ms"]["improved"] is True
    assert m["median_rt_ms"]["percent_change"] == -10.0
    assert m["accuracy"]["improved"] is True
    assert m["miss_count"]["improved"] is False
    assert m["error_count"]["improved"] is None


def test_every_task_has_three_levels_and_harder_is_harder():
    for tt in TaskType:
        levels = [DEFAULT_LEVELS[(tt, d)] for d in Difficulty]
        windows = [c.response_window_ms for c in levels]
        assert windows == sorted(windows, reverse=True)
        assert response_keys_for(levels[0])
