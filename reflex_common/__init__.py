"""reflex-common: code shared by the Reflex client and server.

Mirrors the ``reflex-common`` Maven module of the original design:

* ``enums``       - TaskType, Modality, Difficulty, TrialOutcome, SessionStatus
* ``dtos``        - SessionDto, TrialDto, SessionSummaryDto, AuthRequest, ...
* ``difficulty``  - DifficultyConfig table used by the client (to run tasks)
                    and by the server (to seed the DIFFICULTY_LEVEL table)
* ``validation``  - ResponseValidator (anticipation / timeout / false alarm ...)
* ``statistics``  - SessionStatistics (median, mean, SD, accuracy, error counts)

Because the client and the server use the *same* validator and statistics
code, the report the client shows offline is identical to the report the
server stores after upload.
"""

__version__ = "1.0.0"
