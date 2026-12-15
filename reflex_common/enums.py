"""Enumerations shared by client and server."""
from __future__ import annotations

from enum import Enum


class TaskType(str, Enum):
    SIMPLE_REACTION = "SIMPLE_REACTION"
    CHOICE_REACTION = "CHOICE_REACTION"
    VISUAL_SEARCH = "VISUAL_SEARCH"
    GO_NO_GO = "GO_NO_GO"

    @property
    def display_name(self) -> str:
        return TASK_INFO[self]["name"]

    @property
    def description(self) -> str:
        return TASK_INFO[self]["description"]

    @property
    def supported_modalities(self) -> tuple["Modality", ...]:
        # Visual search is inherently visual: there is no audio version.
        if self is TaskType.VISUAL_SEARCH:
            return (Modality.VISUAL,)
        return (Modality.VISUAL, Modality.AUDIO)


TASK_INFO = {
    TaskType.SIMPLE_REACTION: {
        "name": "Simple Reaction",
        "description": "Press SPACE as soon as the stimulus appears.",
    },
    TaskType.CHOICE_REACTION: {
        "name": "Choice Reaction",
        "description": "Press the key that matches the stimulus as fast as you can.",
    },
    TaskType.VISUAL_SEARCH: {
        "name": "Visual Search",
        "description": "Decide whether the target T is among the distractor Ls.",
    },
    TaskType.GO_NO_GO: {
        "name": "Go / No-Go",
        "description": "Press SPACE for GO stimuli, hold back for NO-GO stimuli.",
    },
}


class Modality(str, Enum):
    VISUAL = "VISUAL"
    AUDIO = "AUDIO"


class Difficulty(str, Enum):
    EASY = "EASY"
    MEDIUM = "MEDIUM"
    HARD = "HARD"


class TrialOutcome(str, Enum):
    """How a single trial was scored.

    HIT               - correct response to a stimulus that required one
    CORRECT_REJECTION - correctly withheld a response (no-go stimulus)
    WRONG_KEY         - responded in time but with the wrong key
    FALSE_ALARM       - responded to a stimulus that required no response
    MISS              - no response before the window closed (timeout / omission)
    ANTICIPATION      - responded before the stimulus or faster than 100 ms
    """

    HIT = "HIT"
    CORRECT_REJECTION = "CORRECT_REJECTION"
    WRONG_KEY = "WRONG_KEY"
    FALSE_ALARM = "FALSE_ALARM"
    MISS = "MISS"
    ANTICIPATION = "ANTICIPATION"

    @property
    def is_correct(self) -> bool:
        return self in (TrialOutcome.HIT, TrialOutcome.CORRECT_REJECTION)

    @property
    def error_type(self) -> str | None:
        """Value stored in TRIAL.error_type (None when the trial was correct)."""
        return None if self.is_correct else self.value


class SessionStatus(str, Enum):
    """States of a test session (Diagram 6, State pattern)."""

    READY = "READY"
    PRACTICE = "PRACTICE"
    RUNNING = "RUNNING"
    FINISHED = "FINISHED"
    UPLOADING = "UPLOADING"
    WAITING_TO_UPLOAD = "WAITING_TO_UPLOAD"
    SAVED = "SAVED"
    CANCELLED = "CANCELLED"
