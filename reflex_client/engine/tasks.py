"""The four concrete tasks. Each changes only what is shown and how a
response is scored; trial timing comes from AbstractReactionTask."""
from __future__ import annotations

import math

from reflex_common.difficulty import (KEY_SPACE, KEY_TARGET_ABSENT,
                                      KEY_TARGET_PRESENT, choice_keys)
from reflex_common.enums import Modality, TaskType, TrialOutcome

from .ports import SearchItem
from .task_base import AbstractReactionTask, TrialSpec

# Colours/shapes chosen so they differ in shape as well as colour.
YELLOW = "#F5C518"
GO_GREEN = "#2E9E4F"
NOGO_RED = "#D93A3A"

CHOICE_STIMULI = {
    #  key: (shape,    colour,    colour name, tone Hz)
    "F": ("circle", "#E53935", "RED", 400.0),
    "J": ("square", "#1E88E5", "BLUE", 1200.0),
    "D": ("triangle", "#43A047", "GREEN", 700.0),
    "K": ("diamond", "#8E24AA", "PURPLE", 2000.0),
}


class SimpleReactionTask(AbstractReactionTask):
    task_type = TaskType.SIMPLE_REACTION
    TONE_HZ = 800.0

    def build_plan(self, count):
        if self.modality is Modality.AUDIO:
            stim = f"TONE_{self.TONE_HZ:.0f}HZ"
        else:
            stim = "YELLOW_CIRCLE"
        return [TrialSpec(i + 1, stim, "TARGET", True, KEY_SPACE) for i in range(count)]

    def present(self, spec):
        if self.modality is Modality.AUDIO:
            self.presenter.play_tone(self.TONE_HZ, self.tone_duration_ms())
        else:
            self.presenter.show_shape("circle", YELLOW)

    def evaluate(self, spec, key, rt_ms) -> TrialOutcome:
        return self.validator.classify(True, KEY_SPACE, key, rt_ms)

    def tone_frequencies(self):
        return [self.TONE_HZ]

    def instructions(self):
        what = "you hear the beep" if self.modality is Modality.AUDIO else "the yellow circle appears"
        return (f"Keep your eyes on the + in the middle.\n"
                f"Press SPACE as soon as {what}.\n"
                f"Do not press before it - early presses count as errors.")

    def key_legend(self):
        return [("SPACE", "stimulus appeared")]


class ChoiceReactionTask(AbstractReactionTask):
    task_type = TaskType.CHOICE_REACTION

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.keys = choice_keys(self.config.choice_count)

    def build_plan(self, count):
        specs = []
        for i, key in enumerate(self._balanced(list(self.keys), count)):
            shape, colour, name, hz = CHOICE_STIMULI[key]
            stim = f"TONE_{hz:.0f}HZ" if self.modality is Modality.AUDIO else f"{name}_{shape.upper()}"
            specs.append(TrialSpec(i + 1, stim, f"CHOICE_{key}", True, key,
                                   {"shape": shape, "color": colour, "hz": hz}))
        return specs

    def present(self, spec):
        if self.modality is Modality.AUDIO:
            self.presenter.play_tone(spec.payload["hz"], self.tone_duration_ms())
        else:
            self.presenter.show_shape(spec.payload["shape"], spec.payload["color"])

    def evaluate(self, spec, key, rt_ms) -> TrialOutcome:
        return self.validator.classify(True, spec.expected_key, key, rt_ms)

    def tone_frequencies(self):
        return [CHOICE_STIMULI[k][3] for k in self.keys]

    def instructions(self):
        kind = "tone" if self.modality is Modality.AUDIO else "shape"
        return (f"Each trial presents one of {len(self.keys)} {kind}s.\n"
                f"Press the matching key as fast and accurately as you can.\n"
                f"The key map stays at the bottom of the screen.")

    def key_legend(self):
        out = []
        for k in self.keys:
            shape, _, name, hz = CHOICE_STIMULI[k]
            out.append((k, f"{hz:.0f} Hz tone" if self.modality is Modality.AUDIO
                        else f"{name.lower()} {shape}"))
        return out


class VisualSearchTask(AbstractReactionTask):
    task_type = TaskType.VISUAL_SEARCH

    def build_plan(self, count):
        n_present = round(count * self.config.target_present_ratio)
        flags = [True] * n_present + [False] * (count - n_present)
        self.rng.shuffle(flags)
        set_size = self.config.distractor_count + 1
        specs = []
        for i, present in enumerate(flags):
            items = self._make_array(set_size, present)
            stim = f"{'T' if present else 'no T'} in set of {set_size}"
            specs.append(TrialSpec(
                i + 1, stim, "TARGET_PRESENT" if present else "TARGET_ABSENT", True,
                KEY_TARGET_PRESENT if present else KEY_TARGET_ABSENT, {"items": items}))
        return specs

    def _make_array(self, set_size: int, present: bool) -> list[SearchItem]:
        cols = math.ceil(math.sqrt(set_size * 1.6))
        rows = math.ceil(set_size * 1.6 / cols)
        cells = [(c, r) for r in range(rows) for c in range(cols)]
        chosen = self.rng.sample(cells, set_size)
        items = []
        for idx, (c, r) in enumerate(chosen):
            jitter_x = self.rng.uniform(-0.25, 0.25)
            jitter_y = self.rng.uniform(-0.25, 0.25)
            x = 0.1 + 0.8 * (c + 0.5 + jitter_x) / cols
            y = 0.1 + 0.8 * (r + 0.5 + jitter_y) / rows
            letter = "T" if (present and idx == 0) else "L"
            items.append(SearchItem(round(x, 4), round(y, 4), letter, self.rng.choice((0, 90, 180, 270))))
        return items

    def present(self, spec):
        self.presenter.show_search_array(spec.payload["items"])

    def evaluate(self, spec, key, rt_ms) -> TrialOutcome:
        return self.validator.classify(True, spec.expected_key, key, rt_ms)

    def instructions(self):
        return ("Look for the letter T among the rotated Ls.\n"
                f"Press {KEY_TARGET_PRESENT} if a T is present, {KEY_TARGET_ABSENT} if there is none.\n"
                "Answer as fast as you can without guessing.")

    def key_legend(self):
        return [(KEY_TARGET_ABSENT, "no T"), (KEY_TARGET_PRESENT, "T present")]


class GoNoGoTask(AbstractReactionTask):
    task_type = TaskType.GO_NO_GO
    GO_HZ, NOGO_HZ = 1000.0, 400.0

    def build_plan(self, count):
        n_nogo = round(count * self.config.no_go_ratio)
        flags = [False] * n_nogo + [True] * (count - n_nogo)
        self.rng.shuffle(flags)
        if flags and not flags[0] and True in flags:   # start with a GO trial
            j = flags.index(True)
            flags[0], flags[j] = flags[j], flags[0]
        audio = self.modality is Modality.AUDIO
        specs = []
        for i, go in enumerate(flags):
            if audio:
                stim = f"TONE_{(self.GO_HZ if go else self.NOGO_HZ):.0f}HZ"
            else:
                stim = "GREEN_CIRCLE" if go else "RED_SQUARE"
            specs.append(TrialSpec(i + 1, stim, "GO" if go else "NO_GO", go, KEY_SPACE if go else None))
        return specs

    def present(self, spec):
        go = spec.should_respond
        if self.modality is Modality.AUDIO:
            self.presenter.play_tone(self.GO_HZ if go else self.NOGO_HZ, self.tone_duration_ms())
        elif go:
            self.presenter.show_shape("circle", GO_GREEN)
        else:
            self.presenter.show_shape("square", NOGO_RED)

    def evaluate(self, spec, key, rt_ms) -> TrialOutcome:
        return self.validator.classify(spec.should_respond, spec.expected_key, key, rt_ms)

    def tone_frequencies(self):
        return [self.GO_HZ, self.NOGO_HZ]

    def instructions(self):
        if self.modality is Modality.AUDIO:
            return ("Press SPACE when you hear the HIGH tone (GO).\n"
                    "Do NOT press for the LOW tone (NO-GO).")
        return ("Press SPACE for the GREEN circle (GO).\n"
                "Do NOT press for the RED square (NO-GO).")

    def key_legend(self):
        if self.modality is Modality.AUDIO:
            return [("SPACE", "high tone only")]
        return [("SPACE", "green circle only")]
