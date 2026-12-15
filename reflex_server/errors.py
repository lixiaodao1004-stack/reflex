"""Domain exceptions raised by services; mapped to HTTP codes in main.py.

Services never import FastAPI, so the business layer stays independent of
the web layer.
"""


class ReflexError(Exception):
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ValidationFailed(ReflexError):
    status_code = 422


class AuthenticationFailed(ReflexError):
    status_code = 401


class NotFound(ReflexError):
    status_code = 404


class Conflict(ReflexError):
    status_code = 409
