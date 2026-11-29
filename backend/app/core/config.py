import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, SecretStr

# Secrets arrive as Docker secrets (one file per secret), never as environment variables.
SECRETS_DIR = Path("/run/secrets")


def read_secret(name: str) -> SecretStr:
    secret_file = SECRETS_DIR / name
    if not secret_file.is_file():
        raise RuntimeError(f"Missing Docker secret: {name}")
    return SecretStr(secret_file.read_text(encoding="utf-8").strip())


class Settings(BaseModel):
    database_url: SecretStr
    session_secret: SecretStr
    gateway_url: str
    cookie_secure: bool
    email_from: str
    session_days: int = 7
    otp_minutes: int = 10
    chat_messages_per_minute: int = 20
    conversation_idle_minutes: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings(
        database_url=read_secret("database_url"),
        session_secret=read_secret("session_secret"),
        gateway_url=os.environ.get("GATEWAY_URL", "http://gateway:8000"),
        cookie_secure=os.environ.get("COOKIE_SECURE", "true").lower() == "true",
        email_from=os.environ.get("EMAIL_FROM", "Foodics <onboarding@resend.dev>"),
    )
