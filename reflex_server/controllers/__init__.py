"""API layer: REST controllers. Each controller only talks to services."""
from . import (auth_controller, history_controller, report_controller,
               session_controller, task_controller)

ROUTERS = [
    auth_controller.router,
    session_controller.router,
    report_controller.router,
    history_controller.router,
    task_controller.router,
]
