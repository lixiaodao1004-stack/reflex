"""ApiClient: HTTPS + JSON calls to the Reflex server.

Never used while trials are running, so network delay can never affect a
reaction time. Errors are split into:

* NetworkError - server unreachable / timeout / 5xx  -> keep data, retry later
* AuthExpired  - 401                                  -> ask the user to log in
* ApiError     - other 4xx                            -> the request itself is wrong
"""
from __future__ import annotations

from typing import Any

import requests

from reflex_common.dtos import (ComparisonDto, PageDto, ProgressDto, ReportDto,
                                SessionDetailDto, SessionDto, TaskOverviewDto,
                                TaskTypeDto, TokenResponse, UploadResultDto,
                                UserDto)


class NetworkError(Exception):
    pass


class ApiError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


class AuthExpired(ApiError):
    pass


class ApiClient:
    def __init__(self, base_url: str, token: str | None = None, timeout: float = 10.0,
                 verify: bool | str = True):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = (3.05, timeout)
        self._http = requests.Session()
        self._http.verify = verify
        self._http.headers["Accept"] = "application/json"

    # ------------------------------------------------------------------ plumbing
    def _request(self, method: str, path: str, *, json_body: Any = None, data: str | None = None,
                 params: dict | None = None, auth: bool = True) -> tuple[int, Any]:
        headers = {}
        if auth:
            if not self.token:
                raise AuthExpired(401, "Not logged in")
            headers["Authorization"] = f"Bearer {self.token}"
        if data is not None:
            headers["Content-Type"] = "application/json"
        params = {k: v for k, v in (params or {}).items() if v is not None}
        try:
            r = self._http.request(method, self.base_url + path, json=json_body, data=data,
                                   params=params, headers=headers, timeout=self.timeout)
        except requests.RequestException as e:
            raise NetworkError(f"Cannot reach server: {e.__class__.__name__}") from e
        if r.status_code >= 500:
            raise NetworkError(f"Server error {r.status_code}")
        body: Any = None
        if r.content:
            try:
                body = r.json()
            except ValueError:
                body = r.text
        if r.status_code == 401:
            raise AuthExpired(401, _detail(body) or "Login required")
        if r.status_code >= 400:
            raise ApiError(r.status_code, _detail(body) or r.reason)
        return r.status_code, body

    # ------------------------------------------------------------------ endpoints
    def health(self) -> bool:
        try:
            self._request("GET", "/api/health", auth=False)
            return True
        except (NetworkError, ApiError):
            return False

    def register(self, username: str, password: str, email: str | None = None) -> TokenResponse:
        _, body = self._request("POST", "/api/auth/register", auth=False,
                                json_body={"username": username, "password": password, "email": email or None})
        tok = TokenResponse.model_validate(body)
        self.token = tok.access_token
        return tok

    def login(self, username: str, password: str) -> TokenResponse:
        _, body = self._request("POST", "/api/auth/login", auth=False,
                                json_body={"username": username, "password": password})
        tok = TokenResponse.model_validate(body)
        self.token = tok.access_token
        return tok

    def me(self) -> UserDto:
        return UserDto.model_validate(self._request("GET", "/api/auth/me")[1])

    def upload_session(self, dto: SessionDto) -> UploadResultDto:
        """POST /api/sessions - 201 new, 200 already stored (safe to retry)."""
        _, body = self._request("POST", "/api/sessions", data=dto.model_dump_json())
        return UploadResultDto.model_validate(body)

    def list_sessions(self, task_type: str | None = None, difficulty: str | None = None,
                      modality: str | None = None, limit: int = 100, offset: int = 0) -> PageDto:
        _, body = self._request("GET", "/api/sessions", params={
            "task_type": task_type, "difficulty": difficulty, "modality": modality,
            "limit": limit, "offset": offset})
        return PageDto.model_validate(body)

    def get_session(self, session_id: str) -> SessionDetailDto:
        return SessionDetailDto.model_validate(self._request("GET", f"/api/sessions/{session_id}")[1])

    def get_report(self, session_id: str) -> ReportDto:
        return ReportDto.model_validate(self._request("GET", f"/api/reports/{session_id}")[1])

    def progress(self, task_type: str, difficulty: str | None = None, modality: str | None = None) -> ProgressDto:
        _, body = self._request("GET", "/api/history/progress", params={
            "task_type": task_type, "difficulty": difficulty, "modality": modality})
        return ProgressDto.model_validate(body)

    def compare(self, a: str, b: str) -> ComparisonDto:
        return ComparisonDto.model_validate(self._request("GET", "/api/history/compare", params={"a": a, "b": b})[1])

    def overview(self) -> list[TaskOverviewDto]:
        return [TaskOverviewDto.model_validate(x) for x in self._request("GET", "/api/history/overview")[1]]

    def tasks(self) -> list[TaskTypeDto]:
        return [TaskTypeDto.model_validate(x) for x in self._request("GET", "/api/tasks", auth=False)[1]]


def _detail(body: Any) -> str:
    if isinstance(body, dict):
        d = body.get("detail")
        if isinstance(d, str):
            return d
        if d is not None:
            return str(d)
    return body if isinstance(body, str) else ""
