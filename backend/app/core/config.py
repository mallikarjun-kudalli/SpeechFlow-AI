"""Application configuration loaded from environment variables."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = Path(__file__).resolve().parents[3]
_LOCALHOST_HOSTNAMES = frozenset({"localhost", "127.0.0.1", "0.0.0.0", "::1"})


def is_localhost_origin(origin: str) -> bool:
    """Return True when an origin URL or host refers to a local loopback interface."""
    cleaned = origin.strip()
    if not cleaned:
        return False
    candidate = cleaned if "://" in cleaned else f"http://{cleaned}"
    hostname = (urlparse(candidate).hostname or "").strip().lower()
    return hostname in _LOCALHOST_HOSTNAMES


class Settings(BaseSettings):
    """Runtime settings for the SpeechFlow AI FastAPI backend."""

    app_name: str = Field(default="SpeechFlow AI", min_length=1)
    app_version: str = Field(default="0.1.0", min_length=1)
    environment: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False
    enable_api_docs: bool | None = None
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    api_prefix: str = "/api"
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    # Database configuration
    database_url: str | None = None
    db_host: str = Field(default="127.0.0.1", min_length=1)
    db_port: int = Field(default=3306, ge=1, le=65535)
    db_name: str = Field(default="speechflow_ai", min_length=1)
    db_user: str = Field(default="speechflow_user", min_length=1)
    db_password: str = ""
    db_echo: bool = False
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=10, ge=0)
    db_pool_recycle: int = Field(default=1800, ge=60)
    db_connect_timeout: int = Field(default=5, ge=1)
    db_ssl_ca: str | None = None
    db_ssl_verify_cert: bool = True
    db_ssl_verify_identity: bool = True

    # Speech recognition & audio upload settings
    whisper_model_size: str = Field(default="small", min_length=1)
    whisper_device: Literal["cpu", "cuda", "auto"] = "cpu"
    whisper_compute_type: Literal[
        "int8", "int8_float16", "int8_float32", "float16", "float32", "default"
    ] = "int8"
    whisper_cpu_threads: int = Field(default=4, ge=0, le=64)
    whisper_preload: bool = False
    whisper_local_files_only: bool = False
    whisper_max_concurrent_inferences: int = Field(default=1, ge=1, le=8)
    max_audio_file_size_mb: int = Field(default=25, ge=1, le=500)

    # WebSocket near-real-time streaming limits & rolling window settings
    ws_chunk_interval_ms: int = Field(default=1500, ge=500, le=5000)
    ws_infer_interval_seconds: float = Field(default=2.0, ge=0.5, le=10.0)
    ws_rolling_window_seconds: float = Field(default=12.0, ge=4.0, le=30.0)
    ws_overlap_seconds: float = Field(default=2.0, ge=0.5, le=10.0)
    ws_max_session_duration_seconds: int = Field(default=300, ge=10, le=1800)
    ws_max_session_bytes: int = Field(default=25 * 1024 * 1024, ge=1024 * 1024, le=100 * 1024 * 1024)
    ws_max_chunk_bytes: int = Field(default=2 * 1024 * 1024, ge=16 * 1024, le=10 * 1024 * 1024)
    ws_max_concurrent_sessions: int = Field(default=2, ge=1, le=16)

    @model_validator(mode="after")
    def validate_runtime_constraints(self) -> "Settings":
        """Enforce streaming window bounds and strict production CORS requirements."""
        if self.ws_overlap_seconds >= self.ws_rolling_window_seconds:
            raise ValueError("WS_OVERLAP_SECONDS must be less than WS_ROLLING_WINDOW_SECONDS.")

        if self.environment == "production":
            normalized_origins = [
                origin.strip() for origin in self.cors_origins if origin.strip()
            ]
            if not normalized_origins:
                raise ValueError(
                    "CORS_ORIGINS must define at least one allowed origin when ENVIRONMENT=production."
                )
            if "*" in normalized_origins:
                raise ValueError(
                    "Wildcard CORS_ORIGINS='*' is not permitted when ENVIRONMENT=production."
                )
            if any(is_localhost_origin(origin) for origin in normalized_origins):
                raise ValueError(
                    "Localhost origins cannot remain active in CORS_ORIGINS when ENVIRONMENT=production. "
                    "Set CORS_ORIGINS to your deployed frontend origin(s)."
                )
        return self

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def max_audio_file_size_bytes(self) -> int:
        """Maximum allowed uploaded audio size in bytes."""
        return self.max_audio_file_size_mb * 1024 * 1024

    @property
    def resolved_database_url(self) -> str:
        """Return explicit DATABASE_URL or construct a PyMySQL URL from DB_* fields."""
        if self.database_url and self.database_url.strip():
            return self.database_url.strip()

        return URL.create(
            drivername="mysql+pymysql",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"charset": "utf8mb4"},
        ).render_as_string(hide_password=False)

    @property
    def safe_database_target(self) -> str:
        """Return a password-redacted database URL suitable for logs."""
        return make_url(self.resolved_database_url).render_as_string(hide_password=True)

    @property
    def should_expose_api_docs(self) -> bool:
        """Expose interactive OpenAPI/Swagger endpoints in non-production unless overridden."""
        if self.enable_api_docs is not None:
            return self.enable_api_docs
        return self.environment != "production"

    def build_mysql_connect_args(self, include_timeout: bool = True) -> dict[str, object]:
        """Build PyMySQL connection arguments including optional managed-DB SSL CA settings."""
        connect_args: dict[str, object] = {}
        if include_timeout:
            connect_args["connect_timeout"] = self.db_connect_timeout

        if self.db_ssl_ca and self.db_ssl_ca.strip():
            connect_args["ssl_ca"] = self.db_ssl_ca.strip()
            connect_args["ssl_verify_cert"] = self.db_ssl_verify_cert
            connect_args["ssl_verify_identity"] = self.db_ssl_verify_identity

        return connect_args

    @field_validator("database_url", "db_ssl_ca", mode="before")
    @classmethod
    def parse_optional_trimmed_str(cls, value: object) -> object:
        """Normalize blank or whitespace-only optional connection strings to None."""
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        return value

    @field_validator("whisper_model_size", "db_host", "db_name", "db_user", mode="before")
    @classmethod
    def strip_required_strings(cls, value: object) -> object:
        """Trim required runtime configuration strings so whitespace-only values fail min_length."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("enable_api_docs", mode="before")
    @classmethod
    def parse_enable_api_docs(cls, value: object) -> object:
        """Convert blank or whitespace-only ENABLE_API_DOCS values into None."""
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        return value

    @field_validator("whisper_local_files_only", mode="before")
    @classmethod
    def parse_whisper_local_files_only(cls, value: object) -> object:
        """Treat blank WHISPER_LOCAL_FILES_ONLY values as False."""
        if value is None:
            return False
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else False
        return value

    @field_validator("environment", mode="before")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        """Normalize environment names to lowercase."""
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        """Normalize log level names to uppercase."""
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("api_prefix", mode="before")
    @classmethod
    def normalize_api_prefix(cls, value: str) -> str:
        """Ensure API route prefixes start with a single slash and have no trailing slash."""
        if not isinstance(value, str):
            raise ValueError("API_PREFIX must be a string.")
        cleaned = value.strip().strip("/")
        return f"/{cleaned}" if cleaned else ""

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """Parse CORS origins from a comma-separated string, JSON array, or Python list."""
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ORIGINS JSON value must be a list of origins.")
                return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        raise ValueError("CORS_ORIGINS must be a comma-separated string or a list of origins.")


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
