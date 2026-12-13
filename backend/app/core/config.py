from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "staging", "production"] = "development"
    secret_key: str = "change-me"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    database_url: str = "postgresql+asyncpg://face:face@localhost:5432/facedb"
    database_sync_url: str = "postgresql+psycopg2://face:face@localhost:5432/facedb"

    storage_backend: Literal["local"] = "local"
    storage_local_path: str = "./data/images"

    log_level: str = "INFO"
    log_json: bool = True

    onnx_providers: str = "CPUExecutionProvider"

    default_search_threshold: float = 0.45
    default_top_k: int = 10

    query_image_retention_days: int = 30

    cors_origins: str = "http://localhost:3000,http://localhost:8081"

    # Face engine
    insightface_model: str = "buffalo_l"
    insightface_root: str = "./data/models"
    face_min_size: int = 40
    face_quality_threshold: float = 0.5
    image_max_pixels: int = 4_000_000
    upload_max_bytes: int = 10 * 1024 * 1024
    blur_threshold: float = 20.0
    face_engine_concurrency: int = 4   # max parallel CPU inference tasks

    # DB pool
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: int = 30

    # Cache TTLs (seconds)
    gallery_cache_ttl: int = 60
    identity_cache_ttl: int = 120

    # Rate limits (requests per minute)
    search_rate_limit: str = "30/minute"
    auth_rate_limit: str = "10/minute"

    @field_validator("secret_key")
    @classmethod
    def secret_key_not_default(cls, v: str) -> str:
        if v == "change-me":
            raise ValueError("SECRET_KEY must be changed from the default value")
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        return v

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",")]

    @property
    def onnx_providers_list(self) -> list[str]:
        return [p.strip() for p in self.onnx_providers.split(",")]


@lru_cache
def get_settings() -> Settings:
    return Settings()
