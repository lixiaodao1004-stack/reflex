from __future__ import annotations

from ..views.history_view import HistoryView
from .base import Controller


class HistoryController(Controller):
    view: HistoryView

    def __init__(self, app, view: HistoryView):
        super().__init__(app, view)
        view.on_filter = lambda *f: self.load()
        view.on_open = lambda sid: app.navigate("report", session_id=sid)
        view.on_compare = self.compare

    def on_show(self, **_) -> None:
        self.load()

    def load(self) -> None:
        api = self.app.api
        task, level, modality = self.view.filters()
        if api is None or not self.model.online.get():
            n = self.model.pending_count.get()
            self.view.set_status(f"Offline — history needs the server ({n} session(s) waiting to upload).")
            self.view.show_sessions([])
            self.view.show_progress(task, [])
            return
        self.view.set_status("Loading…")
        kw = dict(task_type=task and task.value, difficulty=level and level.value, modality=modality and modality.value)

        def got_page(page):
            self.view.show_sessions(page.items)
            more = f" (showing {len(page.items)})" if page.total > len(page.items) else ""
            self.view.set_status(f"{page.total} session(s){more}")

        self.app.bg.run(lambda: api.list_sessions(limit=200, **kw), on_success=got_page,
                        on_error=lambda e: self.view.set_status(self.describe_error(e)))
        if task is None:
            self.view.show_progress(None, [])
        else:
            self.app.bg.run(lambda: api.progress(task.value, kw["difficulty"], kw["modality"]),
                            on_success=lambda p: self.view.show_progress(task, p.points),
                            on_error=lambda e: self.view.set_status(self.describe_error(e)))

    def compare(self, a: str, b: str) -> None:
        api = self.app.api
        if api is None:
            return
        self.view.set_status("Comparing…")

        def done(c):
            self.view.show_comparison(c)
            self.view.set_status("")

        self.app.bg.run(lambda: api.compare(a, b), on_success=done,
                        on_error=lambda e: self.view.set_status(self.describe_error(e)))
