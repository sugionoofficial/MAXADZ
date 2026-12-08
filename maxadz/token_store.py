import keyring
from keyring.errors import KeyringError


class TokenStore:
    """Menyimpan refresh token melalui credential manager milik sistem operasi."""

    SERVICE_NAME = "MAXADZ-CLI"

    def load(self, email: str) -> str | None:
        try:
            return keyring.get_password(self.SERVICE_NAME, email)
        except (KeyringError, RuntimeError, OSError):
            return None

    def save(self, email: str, refresh_token: str) -> bool:
        if not refresh_token:
            return False
        try:
            keyring.set_password(self.SERVICE_NAME, email, refresh_token)
            return True
        except (KeyringError, RuntimeError, OSError):
            return False

    def delete(self, email: str) -> None:
        try:
            keyring.delete_password(self.SERVICE_NAME, email)
        except (KeyringError, RuntimeError, OSError):
            pass
