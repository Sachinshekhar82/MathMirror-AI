"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    """Runtime settings for MathMirror AI backend."""

    model_config = SettingsConfigDict(
        env_file=(str(_BACKEND_ENV), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-3.5-flash-lite", alias="GEMINI_MODEL")
    gemini_fallback_model: str = Field(default="gemini-3-flash-preview", alias="GEMINI_FALLBACK_MODEL")
    gemini_timeout_seconds: float = Field(default=25.0, alias="GEMINI_TIMEOUT_SECONDS")
    gemini_max_retries: int = Field(default=2, alias="GEMINI_MAX_RETRIES")
    max_upload_mb: int = Field(default=10, alias="MAX_UPLOAD_MB")
    allowed_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="ALLOWED_ORIGINS",
    )
    allowed_origin_regex: str = Field(
        default=r"^https://mathmirror(-[a-z0-9-]+)*\.vercel\.app$",
        alias="ALLOWED_ORIGIN_REGEX",
    )

    youtube_api_key: str = Field(default="", alias="YOUTUBE_API_KEY")
    youtube_recommendations_enabled: bool = Field(
        default=True, alias="YOUTUBE_RECOMMENDATIONS_ENABLED"
    )
    youtube_max_results: int = Field(default=3, ge=1, le=5, alias="YOUTUBE_MAX_RESULTS")
    confusion_threshold: int = Field(default=3, ge=1, le=10, alias="CONFUSION_THRESHOLD")
    youtube_region_code: str = Field(default="IN", alias="YOUTUBE_REGION_CODE")
    youtube_request_timeout: float = Field(default=10.0, gt=0.0, alias="YOUTUBE_REQUEST_TIMEOUT")
    youtube_cache_ttl: int = Field(default=3600, ge=0, alias="YOUTUBE_CACHE_TTL")

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def has_gemini_key(self) -> bool:
        key = self.gemini_api_key.strip()
        return bool(key) and key != "your_gemini_api_key_here"

    @property
    def has_youtube_key(self) -> bool:
        key = self.youtube_api_key.strip()
        return bool(key) and key != "your_youtube_api_key_here"


@lru_cache
def get_settings() -> Settings:
    return Settings()
