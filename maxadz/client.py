import time
from typing import Any

import httpx

from .config import Settings


class MaxAdzClient:
    SEND_CODE_PATH = "/api/auth/email/send-code?lang=id"
    REGISTER_PATH = "/api/auth/email/register?lang=id"
    LOGIN_PATH = "/api/auth/email/login?lang=id"
    CLAIM_DAILY_PATH = "/api/marketing/activity/DAILY_LOGIN/claim?lang=id"
    BALANCE_PATH = "/api/points/balance?lang=id"
    REFRESH_PATH = "/api/auth/refresh?lang=id"
    IMAGE_SUBMIT_PATH = "/api/creation/submit?lang=id"

    def __init__(self, settings: Settings):
        self.settings = settings
        self._last_request_at = 0.0
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._http = httpx.Client(
            base_url=settings.base_url,
            timeout=settings.timeout,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": "MAXADZ-Authorized-QA/0.1",
            },
        )

    def _wait_rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        delay = self.settings.request_interval - elapsed
        if delay > 0:
            time.sleep(delay)

    def _request(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        authenticated: bool = False,
    ) -> httpx.Response:
        self._wait_rate_limit()
        headers = {}
        if authenticated:
            if not self._access_token:
                raise RuntimeError("Access token belum tersedia.")
            headers["Authorization"] = f"Bearer {self._access_token}"
        response = self._http.request(method, path, json=payload, headers=headers)
        self._last_request_at = time.monotonic()
        return response

    @staticmethod
    def _json_response(response: httpx.Response) -> dict[str, Any]:
        response.raise_for_status()
        try:
            body = response.json()
        except ValueError as exc:
            raise RuntimeError("Server tidak mengembalikan JSON yang valid.") from exc
        if not isinstance(body, dict):
            raise RuntimeError("Format respons server tidak sesuai.")
        return body

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._json_response(self._request("POST", path, payload=payload))

    def send_code(self, email: str) -> dict[str, Any]:
        return self._post(self.SEND_CODE_PATH, {"email": email})

    def login(self, email: str, password: str) -> dict[str, Any]:
        return self._post(self.LOGIN_PATH, {"email": email, "password": password})

    def register(
        self, email: str, password: str, verification_code: str, invite_code: str
    ) -> dict[str, Any]:
        return self._post(
            self.REGISTER_PATH,
            {
                "email": email,
                "password": password,
                "verificationCode": verification_code,
                "inviteCode": invite_code,
            },
        )

    def set_tokens(self, access_token: str, refresh_token: str) -> None:
        self._access_token = access_token
        self._refresh_token = refresh_token

    @property
    def refresh_token(self) -> str | None:
        return self._refresh_token

    def refresh_access_token(self) -> bool:
        if not self._refresh_token:
            return False
        try:
            body = self._json_response(
                self._request(
                    "POST", self.REFRESH_PATH,
                    payload={"refreshToken": self._refresh_token},
                )
            )
        except httpx.HTTPStatusError:
            return False
        data = body.get("data") or {}
        if body.get("success") is not True or body.get("code") != 0:
            return False
        access = data.get("accessToken")
        refresh = data.get("refreshToken")
        if not access:
            return False
        self._access_token = access
        if refresh:
            self._refresh_token = refresh
        return True

    def refresh_session(self) -> bool:
        """Paksa refresh saat memulai sesi dari akun tersimpan."""
        return self.refresh_access_token()

    def _authorized_json(self, method: str, path: str) -> dict[str, Any]:
        response = self._request(method, path, authenticated=True)
        if response.status_code == 401 and self.refresh_access_token():
            response = self._request(method, path, authenticated=True)
        return self._json_response(response)

    def claim_daily(self) -> dict[str, Any]:
        return self._authorized_json("POST", self.CLAIM_DAILY_PATH)

    def get_balance(self) -> dict[str, Any]:
        return self._authorized_json("GET", self.BALANCE_PATH)

    def submit_image(self, payload: dict[str, Any]) -> dict[str, Any]:
        response = self._request(
            "POST", self.IMAGE_SUBMIT_PATH, payload=payload, authenticated=True
        )
        if response.status_code == 401 and self.refresh_access_token():
            response = self._request(
                "POST", self.IMAGE_SUBMIT_PATH, payload=payload, authenticated=True
            )
        return self._json_response(response)

    def get_creation(self, record_id: str) -> dict[str, Any]:
        if not record_id.isdigit():
            raise ValueError("Record ID tidak valid.")
        return self._authorized_json("GET", f"/api/creation/{record_id}?lang=id")

    def close(self) -> None:
        self._http.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
