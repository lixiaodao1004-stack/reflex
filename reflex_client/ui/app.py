"""ReflexApp: builds the window, wires views to controllers, and owns the
shared services (clock, tone generator, API client, local store, sync)."""
from __future__ import annotations

import logging
import tkinter as tk
from tkinter import ttk

from reflex_common.enums import SessionStatus

from ..config import ClientConfig
from ..engine.clock import HighResClock
from ..engine.tone import ToneGenerator
from ..model import AppModel
from ..storage import (ApiClient, AuthExpired, AuthStore, LocalSessionStore,
                       NetworkError, SavedLogin, SyncService)
from . import theme
from .background import BackgroundRunner
from .controllers.history_controller import HistoryController
from .controllers.home_controller import HomeController
from .controllers.instructions_controller import InstructionsController
from .controllers.login_controller import LoginController
from .controllers.report_controller import ReportController
from .controllers.runner_controller import RunnerController
from .controllers.setup_controller import SetupController
from .tk_adapters import TkScheduler
from .views.header_view import HeaderView
from .views.history_view import HistoryView
from .views.home_view import HomeView
from .views.instructions_view import InstructionsView
from .views.login_view import LoginView
from .views.report_view import ReportView
from .views.runner_view import RunnerView
from .views.setup_view import SetupView
from .widgets.stimulus_canvas import TkStimulusPresenter

log = logging.getLogger("reflex.client")

NO_HEADER = {"login", "runner"}


class ReflexApp:
    def __init__(self, config: ClientConfig | None = None, root: tk.Tk | None = None):
        self.config = config or ClientConfig()
        self.root = root or tk.Tk()
        self.root.title("Reflex — reaction training")
        self.root.geometry("1100x760")
        self.root.minsize(960, 700)
        theme.apply(self.root)

        self.model = AppModel()
        self.clock = HighResClock()
        self.tone = ToneGenerator(enabled=self.config.audio_enabled, bell=self.root.bell,
                                  cache_dir=self.config.data_dir / "tones")
        self.bg = BackgroundRunner(self.root)
        self.scheduler = TkScheduler(self.root)
        self.auth_store = AuthStore(self.config.data_dir)
        self.api: ApiClient | None = None
        self.store: LocalSessionStore | None = None
        self.sync: SyncService | None = None
        self._sync_running = False
        self._tick_started = False

        # ---- views
        self.header = HeaderView(self.root, self.model)
        self.container = ttk.Frame(self.root)
        self.container.pack(side="bottom", fill="both", expand=True)
        runner_view = RunnerView(self.container, self.model)
        self.presenter = TkStimulusPresenter(runner_view.canvas, self.tone)
        views = {
            "login": LoginView(self.container),
            "home": HomeView(self.container, self.model),
            "setup": SetupView(self.container, self.model),
            "instructions": InstructionsView(self.container),
            "runner": runner_view,
            "report": ReportView(self.container, self.model),
            "history": HistoryView(self.container),
        }
        self.views = views
        # ---- controllers
        self.controllers = {
            "login": LoginController(self, views["login"]),
            "home": HomeController(self, views["home"]),
            "setup": SetupController(self, views["setup"]),
            "instructions": InstructionsController(self, views["instructions"]),
            "runner": RunnerController(self, views["runner"]),
            "report": ReportController(self, views["report"]),
            "history": HistoryController(self, views["history"]),
        }
        self.current: str | None = None

        self.header.on_home = lambda: self.navigate("home")
        self.header.on_history = lambda: self.navigate("history")
        self.header.on_sync = lambda: self.sync_now(force=True)
        self.header.on_logout = self.logout
        self.header.on_relogin = lambda: self.navigate(
            "login", message="Log in again to upload your waiting sessions.")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    # ------------------------------------------------------------------ navigation
    def navigate(self, name: str, **kwargs) -> None:
        if self.current is not None:
            self.controllers[self.current].on_hide()
            self.views[self.current].pack_forget()
        if name in NO_HEADER:
            self.header.pack_forget()
        elif not self.header.winfo_ismapped():
            self.header.pack(side="top", fill="x", before=self.container)
        self.current = name
        self.views[name].pack(fill="both", expand=True)
        self.root.update_idletasks()
        self.controllers[name].on_show(**kwargs)

    # ------------------------------------------------------------------ login / logout
    def start(self) -> None:
        saved = self.auth_store.load()
        if saved and saved.token:
            api = ApiClient(saved.server_url, saved.token, timeout=5,
                            verify=self.config.ca_bundle or True)
            self.navigate("login", message="Signing in…")
            self.bg.run(api.me,
                        on_success=lambda u: self.on_logged_in(saved.server_url, u.username, u.id,
                                                               saved.token, online=True, remember=True),
                        on_error=lambda e: self._auto_login_failed(e))
        else:
            self.navigate("login")

    def _auto_login_failed(self, e: BaseException) -> None:
        if isinstance(e, NetworkError):
            self.navigate("login", message="The server is not reachable right now.", offline_option=True)
        elif isinstance(e, AuthExpired):
            self.navigate("login", message="Your login has expired. Please log in again.")
        else:
            self.navigate("login", message=str(e))

    def on_logged_in(self, server_url: str, username: str, user_id: int | None, token: str | None,
                     online: bool, remember: bool) -> None:
        self.api = ApiClient(server_url, token, timeout=self.config.request_timeout_s,
                             verify=self.config.ca_bundle or True)
        self.store = LocalSessionStore(self.config.user_dir(username))
        moved = self.store.recover_abandoned()
        if moved:
            log.info("%d unfinished session(s) moved to 'abandoned'", moved)
        self.sync = SyncService(self.store, self.api)
        self.auth_store.save(SavedLogin(server_url, username, user_id, token if remember else None))
        self.model.server_url.set(server_url)
        self.model.username.set(username)
        self.model.online.set(online)
        self.model.needs_login.set(False)
        self.model.overview.set([])
        self.refresh_pending()
        self.navigate("home")
        self.sync_now()
        if not self._tick_started:
            self._tick_started = True
            self.root.after(self.config.sync_interval_s * 1000, self._tick)

    def logout(self) -> None:
        self.auth_store.forget_token()
        self.api = self.store = self.sync = None
        self.model.username.set(None)
        self.model.online.set(False)
        self.model.pending_count.set(0)
        self.model.needs_login.set(False)
        self.navigate("login")

    # ------------------------------------------------------------------ syncing
    def refresh_pending(self) -> None:
        self.model.pending_count.set(self.store.pending_count() if self.store else 0)

    def _tick(self) -> None:
        try:
            self.sync_now()
        finally:
            self.root.after(self.config.sync_interval_s * 1000, self._tick)

    def sync_now(self, force: bool = False) -> None:
        """Check the connection and upload waiting sessions (never during a test)."""
        sync, api = self.sync, self.api
        if sync is None or api is None or self._sync_running or sync.paused:
            return
        if self.model.needs_login.get() and not force:
            return
        self._sync_running = True

        def work():
            if not api.health():
                return False, []
            return True, sync.sync_all()

        self.bg.run(work, on_success=self._sync_done, on_error=lambda e: self._sync_done((False, [])))

    def _sync_done(self, result) -> None:
        self._sync_running = False
        online, results = result
        was_online = self.model.online.get()
        if any(r.status == "offline" for r in results):
            online = False
        self.model.online.set(online)
        for r in results:
            if r.status == "auth":
                self.model.needs_login.set(True)
            elif r.ok:
                self.controllers["report"].on_background_saved(r)
        self.refresh_pending()
        if online and not was_online and self.current == "home":
            self.controllers["home"].refresh()

    # ------------------------------------------------------------------ shutdown
    def close(self) -> None:
        s = self.model.session.get()
        if s is not None and s.status in (SessionStatus.PRACTICE, SessionStatus.RUNNING):
            s.quit()   # cancelled: not scored, buffer removed
        self.bg.close()
        self.root.destroy()

    def run(self) -> None:
        self.start()
        self.root.mainloop()
