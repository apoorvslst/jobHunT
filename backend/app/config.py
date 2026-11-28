from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    host: str = "127.0.0.1"
    port: int = 8000
    db_path: str = "./data/jobh.db"

    # Polling scheduler
    poll_tick_seconds: int = 15
    max_concurrent_polls: int = 8
    default_region_bias: str = "india,remote"
    crawler_headless: bool = True

    # Optional Free API Keys
    gemini_api_key: str | None = None
    github_token: str | None = None
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    adzuna_countries: str = "in,us"

    # Optional Real-Time Push Alerts
    discord_webhook_url: str | None = None
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    notify_min_score: int = 65

    # Optional Company Careers Contact Probe
    enable_careers_page_probe: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
