"""Reflex desktop client (Tier 1).

MVC structure, as in the JavaFX design:

    ui/views/        View - screens that only display data (Tkinter frames)
    ui/controllers/  Controller - handle user actions, start/stop tests, call the API
    model/           Model - user, settings, current session, trials and report
                     as observable properties (data binding)
    engine/          Task engine - the timing-critical part that runs every trial
    storage/         Local buffer (pending/*.json), API client and sync service
"""

__version__ = "1.0.0"
