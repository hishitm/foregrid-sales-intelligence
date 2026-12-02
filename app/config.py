from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Sales Intelligence API"
    environment: str = "local"
    database_url: str = "postgresql+psycopg://sales:sales@localhost:5432/sales_intelligence"
    upload_dir: Path = Path("./work/uploads")
    artifact_dir: Path = Path("./work/artifacts")
    storage_backend: str = "local"
    supabase_url: str | None = None
    supabase_service_role_key: str | None = None
    supabase_storage_bucket: str = "foregrid-private"
    worker_enabled: bool = True
    worker_poll_seconds: float = 2.0
    worker_lease_seconds: int = 1800
    max_upload_mb: int = 100
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    signup_rate_limit: int = 5
    signup_rate_window_seconds: int = 3600
    rate_limit_secret: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_runtime_security(self):
        if self.max_upload_mb < 1:
            raise ValueError("MAX_UPLOAD_MB must be at least 1")
        if self.signup_rate_limit < 1 or self.signup_rate_window_seconds < 1:
            raise ValueError("Signup rate-limit values must be positive")
        if self.storage_backend.casefold() not in {"local", "supabase"}:
            raise ValueError("STORAGE_BACKEND must be local or supabase")
        if self.worker_poll_seconds < 0.1 or self.worker_lease_seconds < 30:
            raise ValueError("Worker poll and lease settings are out of range")
        if self.environment.casefold() in {"prod", "production"}:
            if not self.database_url.casefold().startswith(("postgresql://", "postgresql+")):
                raise ValueError("Production requires PostgreSQL; SQLite is only supported for local development")
            if urlparse(self.database_url).hostname in {"localhost", "127.0.0.1", "::1"}:
                raise ValueError("Production DATABASE_URL must point to a remote PostgreSQL service")
            if not self.rate_limit_secret or len(self.rate_limit_secret) < 32:
                raise ValueError("Production requires RATE_LIMIT_SECRET with at least 32 characters")
            if self.storage_backend.casefold() != "supabase" or not self.supabase_url or not self.supabase_service_role_key:
                raise ValueError("Production requires Supabase private storage and a server-side service role key")
            if not self.worker_enabled:
                raise ValueError("Production requires WORKER_ENABLED=true to process durable jobs")
            origins = self.allowed_origins
            if not origins or any(origin == "*" or not origin.startswith("https://") for origin in origins):
                raise ValueError("Production CORS_ORIGINS must list explicit HTTPS origins")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
