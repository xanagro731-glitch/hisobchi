"""Application configuration.

All secrets (bot token, AI keys, Google service account) are read ONLY from
environment variables / the `.env` file. Nothing sensitive is hardcoded.
"""
from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent
DEFAULT_SQLITE_URL = f"sqlite+aiosqlite:///{(BACKEND_DIR / 'data' / 'hisobchi.db').as_posix()}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Telegram ---
    bot_token: str = ""
    webapp_url: str = ""  # public HTTPS URL of the Mini App (frontend)
    render_external_url: str = ""  # auto-injected by Render.com on Web Services
    bot_mode: Literal["auto", "polling", "webhook", "off"] = "auto"
    webhook_url: str = ""  # defaults to <webapp origin>/tg/webhook
    webhook_secret: str = ""
    init_data_max_age: int = 86400  # seconds; 0 disables the expiry check

    # --- AI ---
    ai_provider: Literal["gemini", "openai"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    openai_api_key: str = ""
    openai_transcribe_model: str = "gpt-4o-mini-transcribe"
    openai_model: str = "gpt-4o-mini"

    # --- Google Sheets ---
    google_service_account_file: str = ""
    google_service_account_json: str = ""
    google_sheet_id: str = ""  # optional shared spreadsheet (ID or full URL)

    # --- App ---
    database_url: str = DEFAULT_SQLITE_URL
    timezone: str = "Asia/Tashkent"
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "*"
    frontend_dist: str = str(PROJECT_DIR / "frontend" / "dist")
    # DEV ONLY: lets the UI work in a normal browser without Telegram initData.
    # Never enable in production.
    dev_mode: bool = False
    max_audio_mb: int = 10

    @model_validator(mode="after")
    def _finalize(self) -> Settings:
        if not self.database_url.strip():
            self.database_url = DEFAULT_SQLITE_URL
        if not self.webapp_url and self.render_external_url:
            self.webapp_url = self.render_external_url.rstrip("/")
        if self.bot_mode == "auto":
            self.bot_mode = "webhook" if self.render_external_url else "polling"
        if self.bot_mode == "webhook" and not self.webhook_secret and self.bot_token:
            self.webhook_secret = hashlib.sha256(f"hisobchi-wh:{self.bot_token}".encode()).hexdigest()[:32]
        return self

    @property
    def resolved_webhook_url(self) -> str:
        if self.webhook_url:
            return self.webhook_url
        if not self.webapp_url:
            return ""
        p = urlparse(self.webapp_url)
        return f"{p.scheme}://{p.netloc}/tg/webhook"

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
