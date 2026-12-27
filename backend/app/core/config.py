"""Centralized environment configuration using Pydantic BaseSettings."""

from functools import lru_cache
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_DEV_SECRET = "dev-only-change-before-deploy-0123456789abcdef"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "TNPSC AI Academy"
    APP_VERSION: str = "0.2.0"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    APP_DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    LOG_FORMAT: Literal["json", "console"] = "json"
    FRONTEND_URL: str = "http://localhost:5173"
    APPROVAL_ESTIMATED_TIME_TEXT: str = ""

    # Security, JWT & Cookies
    JWT_SECRET_KEY: str = ""
    SECRET_KEY: str = Field(
        default=_DEFAULT_DEV_SECRET,
        min_length=16,
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    REQUIRE_ADMIN_MFA_IN_PRODUCTION: bool = True
    LOGIN_RATE_LIMIT_MAX_ATTEMPTS: int = 5
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 300
    LOGIN_LOCKOUT_SECONDS: int = 900
    EMAIL_VERIFICATION_EXPIRE_HOURS: int = 24
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Database
    POSTGRES_USER: str = "tnpsc_user"
    POSTGRES_PASSWORD: str = ""
    POSTGRES_DB: str = "tnpsc_academy"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: str | None = None
    DATABASE_URL_SYNC: str | None = None
    DB_ECHO: bool = False

    # Redis & Celery
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_URL: str | None = None
    CELERY_BROKER_URL: str | None = None
    CELERY_RESULT_BACKEND: str | None = None

    # SMTP Email Delivery
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@tnpsc-academy.local"
    SMTP_FROM_NAME: str = "TNPSC AI Academy"
    SMTP_USE_TLS: bool = True

    # MinIO Object Storage
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ROOT_USER: str = ""
    MINIO_ROOT_PASSWORD: str = ""
    MINIO_USE_SSL: bool = False
    MINIO_BUCKET_NAME: str = "tnpsc-study-materials"

    # Google Gemini API & Knowledge Base (Backend only — never serialized to frontend)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_EXTRACTION_MAX_OUTPUT_TOKENS: int = Field(default=16384, ge=1024, le=65536)
    GEMINI_REASONING_MODEL: str = "gemini-2.5-pro"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    GEMINI_EMBEDDING_DIMENSIONS: int = 768
    GEMINI_SEARCH_ENABLED: bool = False
    GEMINI_REQUEST_TIMEOUT_SECONDS: int = 90
    GEMINI_REQUEST_MIN_INTERVAL_SECONDS: float = Field(default=4.0, ge=0, le=30)
    GEMINI_MAX_RETRIES: int = 3
    GEMINI_MAX_CONCURRENT_REQUESTS: int = 5
    GEMINI_MAX_OUTPUT_TOKENS: int = 4096
    GEMINI_EMBEDDING_BATCH_SIZE: int = 32
    GEMINI_MONTHLY_TOKEN_LIMIT: int = 5000000
    AI_DAILY_REQUEST_LIMIT: int = 100
    AI_DAILY_TOKEN_LIMIT: int = 250000
    AI_GLOBAL_DAILY_TOKEN_BUDGET: int = 2000000
    AI_MAX_CONTEXT_TOKENS: int = 16000
    AI_MAX_UPLOAD_SIZE_MB: int = 20
    AI_CHAT_HISTORY_RETENTION_DAYS: int = 180
    AI_STREAMING_ENABLED: bool = True
    KNOWLEDGE_CHUNK_SIZE: int = 700
    KNOWLEDGE_CHUNK_OVERLAP: int = 100
    KNOWLEDGE_RETRIEVAL_TOP_K: int = 8
    KNOWLEDGE_MAX_UPLOAD_MB: int = 50

    # Local, open-source discovery and scraping providers (Docker Compose network).
    SEARXNG_BASE_URL: str = "http://localhost:8080"
    DEGOOG_BASE_URL: str = "http://localhost:4444"
    CRAWL4AI_BASE_URL: str = "http://crawl4ai:11235"
    CRAWL4AI_API_TOKEN: str = ""
    WEB_RESEARCH_TIMEOUT_SECONDS: int = 12
    PRACTICE_SCAN_MAX_PAGES: int = 40

    # Offline, resumable TNPSC PYQ ingestion. Gemini is used only by an explicitly
    # invoked CLI worker; public API requests never send uploaded user data to it.
    VANE_BASE_URL: str = ""
    VANE_CHAT_MODEL: str = "gemini-3.5-flash-lite"
    VANE_EMBEDDING_MODEL: str = "gemini-embedding-001"
    VANE_TIMEOUT_SECONDS: int = Field(default=45, ge=5, le=120)
    GEMINI_EVALUATION_MODEL: str = "gemini-3.5-flash-lite"
    MOCK_TEST_STORAGE_DIR: str = ""
    MOCK_TEST_VERIFICATION_BATCH_SIZE: int = Field(default=8, ge=2, le=12)
    MOCK_TEST_VERIFICATION_CONCURRENCY: int = Field(default=4, ge=1, le=8)
    TNPSC_PDF_STAGING_DIR: str = "./data/tnpsc-staging"
    TNPSC_MAX_PDF_MB: int = Field(default=50, ge=1, le=500)
    TNPSC_CRAWL_CONCURRENCY: int = Field(default=2, ge=1, le=3)
    TNPSC_CRAWL_DELAY_SECONDS: float = Field(default=1.0, ge=0, le=60)
    TNPSC_CHUNK_PAGES: int = Field(default=5, ge=1, le=20)
    # OCR engine configuration (PaddleOCR primary with automatic Tesseract fallback).
    OCR_ENGINE: str = "paddleocr"
    PADDLEOCR_LANG: str = "ta"
    PADDLEOCR_USE_ANGLE_CLS: bool = True
    PADDLEOCR_USE_GPU: bool = False

    # Self-hosted TNPSC updates & PYQ link scraper (Apify replacement, LLM-free).
    # Reuses SEARXNG_BASE_URL, DEGOOG_BASE_URL, DEGOOG_API_KEY, CRAWL4AI_BASE_URL,
    # CRAWL4AI_API_TOKEN, and TNPSC_ADMIN_TOKEN.
    TNPSC_SCRAPER_CONCURRENCY: int = Field(default=2, ge=1, le=3)
    TNPSC_SCRAPER_DELAY_SEC: float = Field(default=1.0, ge=0.0, le=60.0)
    TNPSC_SCRAPER_MAX_DEPTH: int = Field(default=1, ge=0, le=3)
    TNPSC_SCRAPER_MAX_PAGES: int = Field(default=150, ge=1, le=2000)
    TNPSC_SCRAPER_EXPORT_DIR: str = "./data/tnpsc-scraper"
    TNPSC_SCRAPER_MAX_PDF_MB: int = Field(default=50, ge=1, le=500)
    TNPSC_SCRAPER_TIMEOUT_SECONDS: float = Field(default=25.0, ge=2.0, le=120.0)
    TNPSC_SCRAPER_SQLITE_PATH: str = "./data/tnpsc-scraper/scraper.db"

    TNPSC_ADMIN_TOKEN: str = ""
    DEGOOG_API_KEY: str = ""
    GEMINI_RETRY_MODEL: str = ""

    @computed_field  # type: ignore[prop-decorator]
    @property
    def jwt_signing_key(self) -> str:
        """Return JWT signing key preferring JWT_SECRET_KEY over SECRET_KEY."""
        return self.JWT_SECRET_KEY.strip() or self.SECRET_KEY

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Reject insecure default signing secrets when running in production."""
        if self.APP_ENV == "production":
            key = self.JWT_SECRET_KEY.strip() or self.SECRET_KEY
            if key == _DEFAULT_DEV_SECRET or len(key) < 32:
                raise ValueError(
                    "Production deployment requires a unique JWT_SECRET_KEY or SECRET_KEY of at least 32 characters."
                )
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def async_database_url(self) -> str:
        """Return async SQLAlchemy connection string (normalizing Render postgres:// URLs)."""
        if self.DATABASE_URL:
            url = self.DATABASE_URL.strip()
            if url.startswith("postgres://"):
                return "postgresql+asyncpg://" + url[len("postgres://") :]
            if url.startswith("postgresql://"):
                return "postgresql+asyncpg://" + url[len("postgresql://") :]
            return url
        return (
            f"postgresql+asyncpg://{quote_plus(self.POSTGRES_USER)}:{quote_plus(self.POSTGRES_PASSWORD)}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sync_database_url(self) -> str:
        """Return sync SQLAlchemy connection string for Alembic migrations."""
        raw = self.DATABASE_URL_SYNC or self.DATABASE_URL
        if raw:
            url = raw.strip()
            if url.startswith("postgres://"):
                return "postgresql+psycopg://" + url[len("postgres://") :]
            if url.startswith("postgresql+asyncpg://"):
                return "postgresql+psycopg://" + url[len("postgresql+asyncpg://") :]
            if url.startswith("postgresql://"):
                return "postgresql+psycopg://" + url[len("postgresql://") :]
            return url
        return (
            f"postgresql+psycopg://{quote_plus(self.POSTGRES_USER)}:{quote_plus(self.POSTGRES_PASSWORD)}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def effective_redis_url(self) -> str:
        """Return Redis connection URL."""
        return self.REDIS_URL or f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def effective_celery_broker_url(self) -> str:
        """Return Celery broker URL."""
        return self.CELERY_BROKER_URL or f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/1"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def effective_celery_result_backend(self) -> str:
        """Return Celery result backend URL."""
        return self.CELERY_RESULT_BACKEND or f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/2"

    @property
    def is_gemini_configured(self) -> bool:
        """Check whether a non-empty Gemini API key is available."""
        return bool(self.GEMINI_API_KEY.strip())

    @property
    def is_smtp_configured(self) -> bool:
        """Check whether SMTP host is configured for outbound email."""
        return bool(self.SMTP_HOST.strip())

    @property
    def effective_cookie_secure(self) -> bool:
        """Always enforce Secure cookies in production even if env flag is omitted."""
        return self.COOKIE_SECURE or self.APP_ENV == "production"


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
