"""Centralized FastAPI exception types and handlers for consistent JSON error responses."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.error import ErrorResponse

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base application exception carrying structured HTTP error metadata."""

    def __init__(
        self,
        detail: str,
        error_code: str,
        status_code: int,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.error_code = error_code
        self.status_code = status_code


class NotFoundError(AppError):
    """Raised when a requested resource does not exist."""

    def __init__(self, detail: str = "Requested resource was not found.") -> None:
        super().__init__(
            detail=detail,
            error_code="not_found",
            status_code=status.HTTP_404_NOT_FOUND,
        )


class DatabaseConnectionError(AppError):
    """Raised when the database cannot be reached or refuses connections."""

    def __init__(
        self,
        detail: str = (
            "Database service is currently unavailable. "
            "Please verify database connectivity and try again."
        ),
    ) -> None:
        super().__init__(
            detail=detail,
            error_code="database_unavailable",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class DatabaseOperationError(AppError):
    """Raised when a database operation fails unexpectedly."""

    def __init__(
        self,
        detail: str = "A database error occurred while processing your request.",
    ) -> None:
        super().__init__(
            detail=detail,
            error_code="database_error",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


class AudioValidationError(AppError):
    """Raised when an uploaded audio file is missing, empty, or unreadable."""

    def __init__(self, detail: str = "Invalid audio file.") -> None:
        super().__init__(
            detail=detail,
            error_code="invalid_audio",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class UnsupportedAudioFormatError(AppError):
    """Raised when an uploaded file has an unsupported audio extension or media type."""

    def __init__(self, detail: str = "Unsupported audio file format.") -> None:
        super().__init__(
            detail=detail,
            error_code="unsupported_audio_format",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )


class AudioTooLargeError(AppError):
    """Raised when an uploaded audio file exceeds the configured size limit."""

    def __init__(self, detail: str = "Uploaded audio file exceeds the maximum allowed size.") -> None:
        super().__init__(
            detail=detail,
            error_code="audio_too_large",
            status_code=413,
        )


class ModelInitializationError(AppError):
    """Raised when the Whisper speech recognition model cannot be loaded."""

    def __init__(
        self,
        detail: str = "Speech recognition model is unavailable or failed to initialize.",
    ) -> None:
        super().__init__(
            detail=detail,
            error_code="whisper_model_unavailable",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class NoSpeechDetectedError(AppError):
    """Raised when decoded audio contains no intelligible speech."""

    def __init__(
        self,
        detail: str = "No intelligible speech was detected in the uploaded audio.",
    ) -> None:
        super().__init__(
            detail=detail,
            error_code="no_speech_detected",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )


class TranscriptionInferenceError(AppError):
    """Raised when Whisper transcription fails unexpectedly during inference."""

    def __init__(
        self,
        detail: str = "Speech recognition failed while processing the audio file.",
    ) -> None:
        super().__init__(
            detail=detail,
            error_code="transcription_failed",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    """Handle domain and infrastructure AppError exceptions cleanly."""
    payload = ErrorResponse(
        detail=exc.detail,
        error_code=exc.error_code,
        status_code=exc.status_code,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=payload.model_dump(exclude_none=True),
    )


async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Convert raw SQLAlchemy exceptions into sanitized JSON responses without leaking credentials."""
    if isinstance(exc, (OperationalError, InterfaceError)):
        logger.error(
            "Database connection failure on %s %s (%s)",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        err = DatabaseConnectionError()
    else:
        logger.error(
            "Database operation failure on %s %s (%s)",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        err = DatabaseOperationError()

    payload = ErrorResponse(
        detail=err.detail,
        error_code=err.error_code,
        status_code=err.status_code,
    )
    return JSONResponse(
        status_code=err.status_code,
        content=payload.model_dump(exclude_none=True),
    )


async def http_exception_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Handle HTTP exceptions with a uniform JSON error payload."""
    detail = exc.detail if isinstance(exc.detail, str) else "HTTP request error."
    payload = ErrorResponse(
        detail=detail,
        error_code="http_error",
        status_code=exc.status_code,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=payload.model_dump(exclude_none=True),
        headers=exc.headers,
    )


async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Handle Pydantic/FastAPI request validation failures."""
    validation_errors = [
        {
            "location": ".".join(str(part) for part in err.get("loc", ())),
            "message": err.get("msg", "Invalid value"),
            "type": err.get("type", "value_error"),
        }
        for err in exc.errors()
    ]
    payload = ErrorResponse(
        detail="Request validation failed.",
        error_code="validation_error",
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        errors=validation_errors,
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=payload.model_dump(exclude_none=True),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log unhandled exceptions and return a sanitized 500 JSON response."""
    logger.exception(
        "Unhandled server error while processing %s %s: %s",
        request.method,
        request.url.path,
        exc,
    )
    payload = ErrorResponse(
        detail="An unexpected internal server error occurred.",
        error_code="internal_server_error",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=payload.model_dump(exclude_none=True),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers on the FastAPI application."""
    app.add_exception_handler(AppError, app_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)
