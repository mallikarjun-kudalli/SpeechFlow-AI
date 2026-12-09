"""Tests for the SpeechFlow AI health endpoint and core configuration."""

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.core.config import Settings
from app.main import create_app
from app.services.whisper_service import WhisperService


def test_health_endpoint_returns_expected_payload() -> None:
    """GET /api/health should return 200 OK with the expected JSON payload."""
    app = create_app(Settings(environment="test"))
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == {
        "status": "healthy",
        "application": "SpeechFlow AI",
    }


def test_health_endpoint_allows_configured_cors_origin() -> None:
    """Configured frontend origin should receive CORS allow headers."""
    app = create_app(
        Settings(
            environment="test",
            cors_origins=["http://localhost:5173"],
        )
    )
    with TestClient(app) as client:
        response = client.get(
            "/api/health",
            headers={"Origin": "http://localhost:5173"},
        )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_unknown_route_returns_structured_404_error() -> None:
    """Unknown endpoints should return the standardized JSON error payload."""
    app = create_app(Settings(environment="test"))
    with TestClient(app) as client:
        response = client.get("/api/non-existent-endpoint")

    assert response.status_code == 404
    body = response.json()
    assert body["status_code"] == 404
    assert body["error_code"] == "http_error"
    assert isinstance(body["detail"], str)


def test_health_endpoint_rejects_post_with_structured_405_error() -> None:
    """Unsupported HTTP methods on /api/health should return a structured 405 error."""
    app = create_app(Settings(environment="test"))
    with TestClient(app) as client:
        response = client.post("/api/health")

    assert response.status_code == 405
    body = response.json()
    assert body["status_code"] == 405
    assert body["error_code"] == "http_error"
    assert isinstance(body["detail"], str)


def test_settings_parses_comma_separated_cors_origins() -> None:
    """Settings should parse comma-separated CORS_ORIGINS strings cleanly."""
    parsed = Settings.parse_cors_origins("http://localhost:5173, http://127.0.0.1:5173")
    assert parsed == ["http://localhost:5173", "http://127.0.0.1:5173"]


def test_settings_parses_json_cors_origins() -> None:
    """Settings should parse JSON array strings for CORS_ORIGINS."""
    parsed = Settings.parse_cors_origins('["http://localhost:5173", "http://127.0.0.1:5173"]')
    assert parsed == ["http://localhost:5173", "http://127.0.0.1:5173"]


def test_settings_builds_and_redacts_mysql_url() -> None:
    """Settings should URL-encode DB credentials and redact passwords in logs."""
    settings = Settings(
        environment="test",
        database_url="",
        db_user="speech_user",
        db_password="p@ss:word#1",
        db_host="127.0.0.1",
        db_port=3306,
        db_name="speechflow_ai",
    )

    assert settings.resolved_database_url.startswith("mysql+pymysql://speech_user:")
    assert "p%40ss%3Aword%231@" in settings.resolved_database_url
    assert "charset=utf8mb4" in settings.resolved_database_url
    assert "p@ss" not in settings.safe_database_target
    assert "p%40ss" not in settings.safe_database_target
    assert "***" in settings.safe_database_target


def test_readiness_endpoint_returns_200_when_database_is_reachable(
    tmp_path: Path,
) -> None:
    """GET /api/health/ready should report database connected when engine responds."""
    db_file = tmp_path / "ready_check.db"
    app = create_app(
        Settings(
            environment="test",
            database_url=f"sqlite:///{db_file.as_posix()}",
        )
    )
    with TestClient(app) as client:
        response = client.get("/api/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "application": "SpeechFlow AI",
        "database": "connected",
        "whisper_loaded": False,
    }


def test_readiness_endpoint_returns_503_when_database_is_unavailable() -> None:
    """GET /api/health/ready should return 503 not_ready without leaking credentials."""
    app = create_app(
        Settings(
            environment="test",
            database_url="mysql+pymysql://secret_user:secret_pass@127.0.0.1:3306/speechflow_ai",
        )
    )
    with patch("app.routes.health.check_database_connectivity", return_value=False):
        with TestClient(app) as client:
            response = client.get("/api/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "application": "SpeechFlow AI",
        "database": "unavailable",
        "whisper_loaded": False,
    }
    assert "secret_pass" not in response.text
    assert "secret_user" not in response.text


def test_production_hides_api_docs_by_default_and_allows_override() -> None:
    """Swagger/OpenAPI routes should be disabled by default in production unless enabled."""
    prod_origins = ["https://speechflow.example.com"]
    prod_default = create_app(
        Settings(environment="production", cors_origins=prod_origins)
    )
    with TestClient(prod_default) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 404

    prod_override = create_app(
        Settings(
            environment="production",
            cors_origins=prod_origins,
            enable_api_docs=True,
        )
    )
    with TestClient(prod_override) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/openapi.json").status_code == 200

    dev_default = create_app(Settings(environment="development"))
    with TestClient(dev_default) as client:
        assert client.get("/docs").status_code == 200


@pytest.mark.parametrize(
    ("raw_value", "environment", "expected_parsed", "expected_exposed"),
    [
        (None, "production", None, False),
        ("", "production", None, False),
        ("   \t ", "production", None, False),
        ("true", "production", True, True),
        ("false", "production", False, False),
        (True, "production", True, True),
        (False, "production", False, False),
        ("", "development", None, True),
        ("false", "development", False, False),
        ("true", "development", True, True),
    ],
)
def test_enable_api_docs_handles_blank_whitespace_and_explicit_values(
    raw_value: object,
    environment: str,
    expected_parsed: bool | None,
    expected_exposed: bool,
) -> None:
    """Blank or whitespace ENABLE_API_DOCS values must normalize cleanly to None."""
    kwargs: dict[str, object] = {"environment": environment}
    if environment == "production":
        kwargs["cors_origins"] = ["https://speechflow.example.com"]
    if raw_value is not None:
        kwargs["enable_api_docs"] = raw_value

    settings = Settings(**kwargs)
    assert settings.enable_api_docs is expected_parsed
    assert settings.should_expose_api_docs is expected_exposed


@pytest.mark.parametrize(
    ("cors_origins", "expected_error_match"),
    [
        (None, "Localhost origins"),
        ([], "at least one allowed origin"),
        (["*"], "Wildcard"),
        (["http://localhost:5173"], "Localhost origins"),
        (["http://127.0.0.1:5173"], "Localhost origins"),
        (["http://[::1]:5173"], "Localhost origins"),
    ],
)
def test_production_rejects_default_wildcard_and_localhost_cors_origins(
    cors_origins: list[str] | None,
    expected_error_match: str,
) -> None:
    """Production settings must fail fast when CORS_ORIGINS defaults to localhost or wildcard."""
    kwargs: dict[str, object] = {"environment": "production"}
    if cors_origins is not None:
        kwargs["cors_origins"] = cors_origins

    with pytest.raises(ValidationError, match=expected_error_match):
        Settings(**kwargs)


def test_whisper_local_files_only_setting_forwarded_to_model() -> None:
    """WHISPER_LOCAL_FILES_ONLY should parse blank strings cleanly and forward to WhisperModel."""
    blank_setting = Settings(environment="test", whisper_local_files_only="")
    assert blank_setting.whisper_local_files_only is False

    offline_setting = Settings(environment="test", whisper_local_files_only="true")
    assert offline_setting.whisper_local_files_only is True

    service = WhisperService(offline_setting)
    with patch("app.services.whisper_service.WhisperModel") as mock_whisper_cls:
        service.load_model()

    mock_whisper_cls.assert_called_once_with(
        offline_setting.whisper_model_size,
        device=offline_setting.whisper_device,
        compute_type=offline_setting.whisper_compute_type,
        cpu_threads=offline_setting.whisper_cpu_threads,
        local_files_only=True,
    )


def test_settings_builds_optional_mysql_ssl_connect_args() -> None:
    """Managed MySQL SSL CA settings should only be added when db_ssl_ca is configured."""
    plain = Settings(environment="test", db_ssl_ca=None, db_connect_timeout=7)
    assert plain.build_mysql_connect_args() == {"connect_timeout": 7}

    ssl_enabled = Settings(
        environment="test",
        db_ssl_ca="/etc/ssl/certs/rds-ca.pem",
        db_ssl_verify_cert=True,
        db_ssl_verify_identity=False,
        db_connect_timeout=9,
    )
    assert ssl_enabled.build_mysql_connect_args() == {
        "connect_timeout": 9,
        "ssl_ca": "/etc/ssl/certs/rds-ca.pem",
        "ssl_verify_cert": True,
        "ssl_verify_identity": False,
    }


def test_settings_normalizes_blank_optional_fields_and_rejects_whitespace_required_fields() -> None:
    """Whitespace-only optional DB fields normalize to None while required settings fail fast."""
    settings = Settings(
        environment="production",
        cors_origins=["https://speechflow-ai-five.vercel.app"],
        database_url="   ",
        db_ssl_ca=" /etc/ssl/certs/ca-certificates.crt ",
        db_host="gateway01.example.tidbcloud.com",
        db_port=4000,
        whisper_model_size="tiny",
        whisper_cpu_threads=1,
        ws_max_concurrent_sessions=1,
    )
    assert settings.database_url is None
    assert settings.db_ssl_ca == "/etc/ssl/certs/ca-certificates.crt"
    assert settings.should_expose_api_docs is False
    assert settings.build_mysql_connect_args()["ssl_ca"] == "/etc/ssl/certs/ca-certificates.crt"

    blank_ssl = Settings(environment="test", db_ssl_ca="   \t ")
    assert blank_ssl.db_ssl_ca is None
    assert blank_ssl.build_mysql_connect_args() == {"connect_timeout": 5}

    for invalid_kwargs in (
        {"environment": "test", "whisper_model_size": "   "},
        {"environment": "test", "db_host": "   "},
        {"environment": "test", "db_name": "   "},
        {"environment": "test", "db_user": "   "},
    ):
        with pytest.raises(ValidationError):
            Settings(**invalid_kwargs)  # type: ignore[arg-type]
