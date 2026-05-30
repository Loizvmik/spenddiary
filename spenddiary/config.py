from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    telegram_bot_token: str = Field(alias="TELEGRAM_BOT_TOKEN")
    groq_api_key: str = Field(alias="GROQ_API_KEY")
    openrouter_api_key: str = Field(alias="OPENROUTER_API_KEY")
    openrouter_model: str = Field(alias="OPENROUTER_MODEL")
    google_service_account_json: str = Field(alias="GOOGLE_SERVICE_ACCOUNT_JSON")
    google_spreadsheet_id: str = Field(alias="GOOGLE_SPREADSHEET_ID")
    tz: str = Field(default="Europe/Moscow", alias="TZ")

