from __future__ import annotations

from reflex_common.enums import TaskType

from ..views.home_view import HomeView
from .base import Controller


class HomeController(Controller):
    view: HomeView

    def __init__(self, app, view: HomeView):
        super().__init__(app, view)
        view.on_choose_task = self.choose_task

    def on_show(self, **_) -> None:
        self.refresh()

    def refresh(self) -> None:
        api = self.app.api
        if api is None or not self.model.online.get():
            return
        self.app.bg.run(api.overview, on_success=self.model.overview.set,
                        on_error=lambda e: self.describe_error(e))

    def choose_task(self, task: TaskType) -> None:
        self.app.navigate("setup", task=task)
