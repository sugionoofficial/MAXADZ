import logging
import time
from typing import Any

import httpx

from .config import Settings

logger = logging.getLogger("maxadz")


class MaxAdzClient:
    SEND_CODE_PATH = "/api/auth/email/send-code?lang=id"
    REGISTER_PATH = "/api/auth/email/register?lang=id"

    def __init__(self, settings: Settings):
        self.settings = settings
        self._last_request_at = 0.0
        self._http = httpx.Client(
            base_url=settings.base_url,
            timeout=settings.timeout,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": "MAXADZ-Authorized-QA/0.1",
            },
        )

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        elapsed = time.monotonic() - self._last_request_at
        delay = self.settings.request_interval - elapsed
        if delay > 0:
            time.sleep(delay)

        # Never log request bodies: they contain email, password, and OTP.
        response = self._http.post(path, json=payload)
        self._last_request_at = time.monotonic()
        response.raise_for_status()
        try:
            body = response.json()
        except ValueError as exc:
            raise RuntimeError("Server tidak mengembalikan JSON yang valid.") from exc
        if not isinstance(body, dict):
            raise RuntimeError("Format respons server tidak sesuai.")
        return body

    def send_code(self, email: str) -> dict[str, Any]:
        return self._post(self.SEND_CODE_PATH, {"email": email})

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

    def close(self) -> None:
        self._http.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
