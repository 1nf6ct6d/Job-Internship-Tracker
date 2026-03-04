from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="dev", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    sqlite_path: str = Field(default="data/sqlite/jit.db", alias="SQLITE_PATH")

    # Comma-separated in .env; split into list for filtering.
    internship_keywords: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["internship", "intern", "стажировка", "стажер", "trainee"],
        alias="INTERNSHIP_KEYWORDS",
    )
    filter_mode: str = Field(default="strict_de", alias="FILTER_MODE")
    strict_de_keywords: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["data engineer", "инженер данных"],
        alias="STRICT_DE_KEYWORDS",
    )
    role_keywords: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "data engineer",
            "инженер данных",
            "data analyst",
            "аналитик данных",
            "data science",
            "data scientist",
        ],
        alias="ROLE_KEYWORDS",
    )

    telegram_bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")
    telegram_chat_id: str = Field(default="", alias="TELEGRAM_CHAT_ID")

    hh_api_base_url: str = Field(default="https://api.hh.ru", alias="HH_API_BASE_URL")
    hh_bigtech_employers: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["ozon:2180", "yandex:1740", "sber:3529", "mts:3776"],
        alias="HH_BIGTECH_EMPLOYERS",
    )
    hh_per_page: int = Field(default=100, alias="HH_PER_PAGE")
    hh_max_pages: int = Field(default=2, alias="HH_MAX_PAGES")
    hh_search_text: str = Field(
        default="internship OR intern OR стажер OR стажировка",
        alias="HH_SEARCH_TEXT",
    )
    http_timeout_sec: int = Field(default=20, alias="HTTP_TIMEOUT_SEC")
    retry_attempts: int = Field(default=3, alias="RETRY_ATTEMPTS")
    retry_initial_delay_sec: float = Field(default=1.0, alias="RETRY_INITIAL_DELAY_SEC")
    retry_backoff_factor: float = Field(default=2.0, alias="RETRY_BACKOFF_FACTOR")
    max_telegram_notifications: int = Field(default=5, alias="MAX_TELEGRAM_NOTIFICATIONS")
    exports_dir: str = Field(default="exports", alias="EXPORTS_DIR")

    @field_validator(
        "internship_keywords",
        "strict_de_keywords",
        "role_keywords",
        "hh_bigtech_employers",
        mode="before",
    )
    @classmethod
    def parse_keywords(cls, value: object) -> list[str] | object:
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value

    @field_validator("filter_mode")
    @classmethod
    def validate_filter_mode(cls, value: str) -> str:
        allowed = {"strict_de", "data_internships"}
        normalized = value.strip().lower()
        if normalized not in allowed:
            raise ValueError(f"FILTER_MODE must be one of: {', '.join(sorted(allowed))}")
        return normalized


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
