from __future__ import annotations

from ...storage import ApiClient, NetworkError
from ..views.login_view import LoginView
from .base import Controller


class LoginController(Controller):
    view: LoginView

    def __init__(self, app, view: LoginView):
        super().__init__(app, view)
        view.on_login = self.login
        view.on_register = self.register
        view.on_offline = self.continue_offline

    def on_show(self, message: str = "", offline_option: bool = False, **_) -> None:
        saved = self.app.auth_store.load()
        self.view.server.set(saved.server_url if saved else self.app.config.server_url)
        if saved and not self.view.username.get():
            self.view.username.set(saved.username)
        self.view.password.set("")
        self.view.set_busy(False)
        self.view.set_error(message)
        self.view.set_offline_option(saved.username if (offline_option and saved) else None)
        self.view.focus_first()

    def _client(self, server: str) -> ApiClient:
        return ApiClient(server, timeout=self.app.config.request_timeout_s,
                         verify=self.app.config.ca_bundle or True)

    def login(self, server: str, username: str, password: str, remember: bool) -> None:
        api = self._client(server)
        self.view.set_busy(True)
        self.app.bg.run(lambda: api.login(username, password),
                        on_success=lambda tok: self._logged_in(server, tok, remember),
                        on_error=lambda e: self._failed(e, username))

    def register(self, server: str, username: str, password: str, email: str, remember: bool) -> None:
        api = self._client(server)
        self.view.set_busy(True)
        self.app.bg.run(lambda: api.register(username, password, email or None),
                        on_success=lambda tok: self._logged_in(server, tok, remember),
                        on_error=lambda e: self._failed(e, username))

    def _logged_in(self, server: str, tok, remember: bool) -> None:
        self.view.set_busy(False)
        self.app.on_logged_in(server, tok.user.username, tok.user.id, tok.access_token,
                              online=True, remember=remember)

    def _failed(self, e: BaseException, username: str) -> None:
        self.view.set_busy(False)
        if isinstance(e, NetworkError):
            self.view.set_error(f"Cannot reach the server at {self.view.server.get()}. "
                                "Check that it is running and the address is right.")
            saved = self.app.auth_store.load()
            if saved and saved.username.lower() == username.lower():
                self.view.set_offline_option(saved.username)
        else:
            self.view.set_error(self.describe_error(e))

    def continue_offline(self) -> None:
        saved = self.app.auth_store.load()
        if not saved:
            return
        self.app.on_logged_in(saved.server_url, saved.username, saved.user_id, saved.token,
                              online=False, remember=True)
