from __future__ import annotations

from typing import TYPE_CHECKING

from ...storage import ApiError, AuthExpired, NetworkError

if TYPE_CHECKING:
    from ..app import ReflexApp


class Controller:
    def __init__(self, app: "ReflexApp", view):
        self.app = app
        self.view = view

    @property
    def model(self):
        return self.app.model

    def on_show(self, **kwargs) -> None:
        pass

    def on_hide(self) -> None:
        pass

    def describe_error(self, e: BaseException) -> str:
        """Turn an API error into a message and update connection state."""
        if isinstance(e, NetworkError):
            self.model.online.set(False)
            return "Cannot reach the server. You can keep training; results upload later."
        if isinstance(e, AuthExpired):
            self.model.needs_login.set(True)
            return "Your login has expired. Please log in again."
        if isinstance(e, ApiError):
            return e.detail
        return f"Unexpected error: {e}"
