from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    app_name: str = "智扫通 RoboCare AI"
    environment: Literal["development", "test", "production"] = "development"
    api_prefix: str = "/api/v1"
    secret_key: str = "change-me-in-production"
    access_token_minutes: int = 30
    refresh_token_days: int = 7
    database_url: str = "sqlite:///./robocare.db"
    redis_url: str = "redis://localhost:6379/0"
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "robocare_knowledge"
    vector_size: int = 1024
    upload_dir: Path = Path("storage/uploads")
    max_upload_mb: int = 20

    ai_provider: Literal["dashscope", "openai", "fake"] = "dashscope"
    ai_api_key: str | None = Field(default=None, validation_alias="AI_API_KEY")
    ai_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    chat_model: str = "qwen3-max"
    embedding_model: str = "text-embedding-v4"
    rerank_model: str = "qwen3-rerank"
    rerank_enabled: bool = True
    ai_timeout_seconds: float = 45.0
    ai_max_retries: int = 2
    langsmith_tracing: bool = False

    qdrant_timeout_seconds: float = 10.0
    retrieval_cache_ttl_seconds: int = 300

    celery_task_always_eager: bool = False
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 60
    cors_origins: str = "http://localhost:5173,http://localhost:8080"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def ai_configured(self) -> bool:
        return self.ai_provider == "fake" or bool(self.ai_api_key)

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.environment == "production" and self.secret_key == "change-me-in-production":
            raise ValueError("生产环境必须设置 SECRET_KEY")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
