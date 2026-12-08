from dataclasses import dataclass
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    base_url: str
    timeout: float
    request_interval: float
    log_level: str


def load_settings() -> Settings:
    load_dotenv()
    settings = Settings(
        base_url=os.getenv("MAXADZ_BASE_URL", "https://maxadz.com").strip().rstrip("/"),
        timeout=float(os.getenv("HTTP_TIMEOUT", "20")),
        request_interval=float(os.getenv("REQUEST_INTERVAL", "3")),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
    if settings.timeout <= 0:
        raise ValueError("HTTP_TIMEOUT harus lebih besar dari 0.")
    if settings.request_interval < 1:
        raise ValueError("REQUEST_INTERVAL minimal 1 detik.")
    return settings
