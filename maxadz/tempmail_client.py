import re
from typing import Any
from urllib.parse import quote

import httpx


class TempMailClient:
    """Client REST untuk instance Tempmail-MCP milik pengguna."""

    def __init__(self, base_url: str, provider: str = "gmail", timeout: float = 20.0):
        self.base_url = base_url.strip().rstrip("/")
        self.provider = provider.strip()
        if not self.base_url.startswith(("http://", "https://")):
            raise ValueError("TEMPMAIL_API_URL harus diawali http:// atau https://.")
        if not self.provider:
            raise ValueError("TEMPMAIL_PROVIDER tidak boleh kosong.")
        self.http = httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            headers={"Accept": "application/json", "User-Agent": "MAXADZ-TempMail-QA/1.0"},
        )

    def _json(self, response: httpx.Response) -> Any:
        response.raise_for_status()
        try:
            return response.json()
        except ValueError as exc:
            raise RuntimeError("Tempmail-MCP mengembalikan respons JSON yang tidak valid.") from exc

    def health(self) -> dict[str, Any]:
        return self._json(self.http.get("/api/health"))

    def create_alias(self, tag_length: int = 10) -> dict[str, str]:
        result = self._json(
            self.http.post(
                "/api/email",
                params={"name": self.provider},
                json={"min_name_length": tag_length, "max_name_length": tag_length},
            )
        )
        if not isinstance(result, dict) or not result.get("email") or not result.get("token"):
            raise RuntimeError("Tempmail-MCP tidak mengembalikan email dan token mailbox.")
        return {
            "email": str(result["email"]),
            "token": str(result["token"]),
            "provider": str(result.get("provider") or self.provider),
        }

    def list_messages(self, email: str, token: str, provider: str) -> list[dict[str, Any]]:
        result = self._json(
            self.http.get(
                f"/api/email/{quote(email, safe='')}/messages",
                params={"token": token, "name": provider},
            )
        )
        if not isinstance(result, list):
            raise RuntimeError("Format daftar pesan Tempmail-MCP tidak sesuai.")
        return [item for item in result if isinstance(item, dict)]

    def read_message(
        self, email: str, message_id: str, token: str, provider: str
    ) -> dict[str, Any]:
        result = self._json(
            self.http.get(
                f"/api/email/{quote(email, safe='')}/message/{quote(message_id, safe='')}",
                params={"token": token, "name": provider},
            )
        )
        if not isinstance(result, dict):
            raise RuntimeError("Format isi pesan Tempmail-MCP tidak sesuai.")
        return result

    @staticmethod
    def extract_otp(message: dict[str, Any]) -> str | None:
        text = "\n".join(
            str(message.get(key) or "")
            for key in ("subject", "body_text", "body_html")
        )
        patterns = (
            r"(?i)(?:otp|verification\s*code|verify\s*code|security\s*code|kode\s*verifikasi|kode)\D{0,35}(\d{4,8})",
            r"(?<!\d)(\d{6})(?!\d)",
        )
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1)
        return None

    def close(self) -> None:
        self.http.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
