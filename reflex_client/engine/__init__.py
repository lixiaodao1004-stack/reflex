"""Task engine: runs every trial (Diagram 3, highlighted block).

TaskFactory (Factory Method) -> ReactionTask (Strategy) implemented by
AbstractReactionTask (Template Method: wait -> present -> capture -> evaluate)
and its four subclasses; TrialListener (Observer); TestSession (State).

The engine never touches the network and is independent of the GUI toolkit:
it draws through a StimulusPresenter and schedules through a Scheduler, so it
can be unit-tested with fakes and driven by Tkinter in the real app.
"""
from .clock import HighResClock, ReactionTimer
from .factory import TaskFactory
from .session import InvalidSessionAction, TestSession
from .task_base import (AbstractReactionTask, ReactionTask, TrialListener,
                        TrialRecord, TrialSpec)

__all__ = [
    "HighResClock", "ReactionTimer", "TaskFactory", "TestSession", "InvalidSessionAction",
    "ReactionTask", "AbstractReactionTask", "TrialListener", "TrialRecord", "TrialSpec",
]
