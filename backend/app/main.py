"""FastAPI application entry point for SpeechFlow AI."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings
from app.core.exceptions import ModelInitializationError, register_exception_handlers
from app.core.logging import configure_logging
from app.database import check_database_connectivity, close_database, init_database
from app.routes import api_router
from app.services.streaming_service import StreamingSessionManager
from app.services.whisper_service import WhisperService

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown lifecycle events."""
    settings: Settings = app.state.settings
    logger.info(
        "Starting %s (version=%s, environment=%s)",
        settings.app_name,
        settings.app_version,
        settings.environment,
    )
    if settings.environment != "test":
        check_database_connectivity(app.state.db_engine)
        if settings.whisper_preload:
            try:
                app.state.whisper_service.load_model()
            except ModelInitializationError as exc:
                logger.warning("Preloading Whisper model skipped/failed: %s", exc.detail)
    yield
    close_database(app)
    logger.info("Shutting down %s", settings.app_name)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the SpeechFlow AI FastAPI application."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    docs_enabled = resolved_settings.should_expose_api_docs
    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description="Multilingual speech-to-text assistant API.",
        debug=resolved_settings.debug,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings

    if settings is not None:
        app.dependency_overrides[get_settings] = lambda: resolved_settings

    init_database(app, resolved_settings)
    app.state.whisper_service = WhisperService(resolved_settings)
    app.state.streaming_session_manager = StreamingSessionManager(
        max_concurrent_sessions=resolved_settings.ws_max_concurrent_sessions
    )

    allow_wildcard_origin = "*" in resolved_settings.cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=not allow_wildcard_origin,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=resolved_settings.api_prefix)

    return app


app = create_app()
