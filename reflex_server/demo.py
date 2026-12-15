"""Generate realistic simulated sessions (demo data and tests)."""
from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta, timezone

from reflex_common.difficulty import (KEY_SPACE, KEY_TARGET_ABSENT,
                                      KEY_TARGET_PRESENT, choice_keys,
                                      get_config)
from reflex_common.dtos import SessionDto, TrialDto
from reflex_common.enums import (Difficulty, Modality, SessionStatus,
                                 TaskType)
from reflex_common.validation import DEFAULT_VALIDATOR


def simulate_session(task: TaskType, level: Difficulty = Difficulty.MEDIUM,
                     modality: Modality = Modality.VISUAL, *, started_at: datetime | None = None,
                     skill: float = 0.0, seed: int | None = None) -> SessionDto:
    """``skill`` from 0 (beginner) to 1 (well trained) shifts RT and error rates."""
    rng = random.Random(seed)
    cfg = get_config(task, level)
    started_at = started_at or datetime.now(timezone.utc)
    base_rt = {TaskType.SIMPLE_REACTION: 290, TaskType.CHOICE_REACTION: 430,
               TaskType.VISUAL_SEARCH: 900, TaskType.GO_NO_GO: 360}[task]
    base_rt *= (1.0 - 0.18 * skill)
    if task is TaskType.VISUAL_SEARCH:
        base_rt += 18 * cfg.distractor_count
    if task is TaskType.CHOICE_REACTION:
        base_rt += 60 * (cfg.choice_count - 2)
    err = 0.10 * (1.0 - 0.6 * skill)

    trials, t_ms = [], 0.0
    for n in range(1, cfg.trial_count + 1):
        t_ms += rng.uniform(cfg.foreperiod_min_ms, cfg.foreperiod_max_ms)
        should = True
        if task is TaskType.SIMPLE_REACTION:
            stim, stype, expected = ("TONE_800HZ" if modality is Modality.AUDIO else "YELLOW_CIRCLE"), "TARGET", KEY_SPACE
        elif task is TaskType.CHOICE_REACTION:
            expected = rng.choice(choice_keys(cfg.choice_count))
            stim, stype = f"CHOICE_{expected}", f"CHOICE_{expected}"
        elif task is TaskType.VISUAL_SEARCH:
            present = rng.random() < cfg.target_present_ratio
            expected = KEY_TARGET_PRESENT if present else KEY_TARGET_ABSENT
            stim = f"{'T' if present else 'no T'} among {cfg.distractor_count} L"
            stype = "TARGET_PRESENT" if present else "TARGET_ABSENT"
        else:
            should = rng.random() >= cfg.no_go_ratio
            expected = KEY_SPACE if should else None
            stim, stype = ("GREEN_CIRCLE", "GO") if should else ("RED_SQUARE", "NO_GO")

        r = rng.random()
        rt: float | None = max(120.0, rng.gauss(base_rt, base_rt * 0.18))
        key: str | None = expected
        if not should:
            if r < err * 2:
                key, rt = KEY_SPACE, max(150.0, rng.gauss(base_rt * 0.85, 40))
            else:
                key, rt = None, None
        elif r < err * 0.3:
            rt = rng.uniform(-200, 90)          # anticipation
        elif r < err * 0.6:
            key, rt = None, None                # miss
        elif r < err and task in (TaskType.CHOICE_REACTION, TaskType.VISUAL_SEARCH):
            others = [k for k in (choice_keys(cfg.choice_count) if task is TaskType.CHOICE_REACTION
                                  else (KEY_TARGET_ABSENT, KEY_TARGET_PRESENT)) if k != expected]
            key = rng.choice(others)
        if rt is not None and rt > cfg.response_window_ms:
            key, rt = None, None
        outcome = DEFAULT_VALIDATOR.classify(should, expected, key, rt)
        trials.append(TrialDto(
            trial_number=n, stimulus=stim, stimulus_type=stype, should_respond=should,
            expected_key=expected, response_key=key, reaction_time_ms=None if rt is None else round(rt, 2),
            stimulus_onset_ms=round(t_ms, 1), is_correct=outcome.is_correct, outcome=outcome,
            error_type=outcome.error_type))
        t_ms += (rt or cfg.response_window_ms) + cfg.inter_trial_interval_ms

    return SessionDto(
        id=uuid.UUID(int=rng.getrandbits(128), version=4) if seed is not None else uuid.uuid4(),
        task_type=task, modality=modality, difficulty=level,
        started_at=started_at, ended_at=started_at + timedelta(milliseconds=t_ms),
        status=SessionStatus.FINISHED, trials=trials, client_version="demo")
