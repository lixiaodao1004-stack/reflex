"""ResponseValidator: turns a raw response into a TrialOutcome.

Used live by the client task engine and again by the server, which
re-scores every uploaded trial from its raw fields. Because every trial is
stored (not only the summary), the server can recalculate all reports if
these rules ever change.
"""
from __future__ import annotations

from .difficulty import ANTICIPATION_THRESHOLD_MS
from .enums import TrialOutcome


class ResponseValidator:
    def __init__(self, anticipation_threshold_ms: float = ANTICIPATION_THRESHOLD_MS):
        self.anticipation_threshold_ms = anticipation_threshold_ms

    def classify(
        self,
        should_respond: bool,
        expected_key: str | None,
        response_key: str | None,
        reaction_time_ms: float | None,
    ) -> TrialOutcome:
        """Score one trial.

        ``reaction_time_ms`` is measured from stimulus onset. A response given
        *before* onset is stored as a negative value, so it is always an
        anticipation.
        """
        if response_key is None:
            # No response: an omission when one was needed, otherwise correct.
            return TrialOutcome.MISS if should_respond else TrialOutcome.CORRECT_REJECTION

        if reaction_time_ms is None or reaction_time_ms < self.anticipation_threshold_ms:
            return TrialOutcome.ANTICIPATION

        if not should_respond:
            return TrialOutcome.FALSE_ALARM

        if expected_key is not None and response_key != expected_key:
            return TrialOutcome.WRONG_KEY

        return TrialOutcome.HIT


DEFAULT_VALIDATOR = ResponseValidator()
