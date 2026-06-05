from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    telegram_bot_token: str = Field(alias="TELEGRAM_BOT_TOKEN")
    groq_api_key: str = Field(alias="GROQ_API_KEY")
    openrouter_api_key: str = Field(alias="OPENROUTER_API_KEY")
    openrouter_model: str = Field(alias="OPENROUTER_MODEL")
    google_service_account_file: str | None = Field(default=None, alias="GOOGLE_SERVICE_ACCOUNT_FILE")
    google_service_account_json: str | None = Field(default=None, alias="GOOGLE_SERVICE_ACCOUNT_JSON")
    google_spreadsheet_id: str = Field(alias="GOOGLE_SPREADSHEET_ID")
    tz: str = Field(default="Europe/Moscow", alias="TZ")

    def google_service_account_info(self) -> dict[str, Any]:
        if self.google_service_account_file:
            file_path = Path(self.google_service_account_file).expanduser()
            return json.loads(file_path.read_text(encoding="utf-8"))
        if self.google_service_account_json:
            return json.loads(self.google_service_account_json)
        raise ValueError("Either GOOGLE_SERVICE_ACCOUNT_FILE or GOOGLE_SERVICE_ACCOUNT_JSON must be set")
