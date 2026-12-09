"""Health check route handlers."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse

from app.core.config import Settings, get_settings
from app.database import check_database_connectivity
from app.schemas.health import HealthResponse, ReadinessResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Check service health",
    description="Verify that the SpeechFlow AI FastAPI backend is running and responsive.",
)
async def get_health(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    """Return current health status and application identity."""
    return HealthResponse(
        status="healthy",
        application=settings.app_name,
    )


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ReadinessResponse,
            "description": "Database connectivity check failed.",
        }
    },
    summary="Check database readiness",
    description="Verify database connectivity and report whether the Whisper model is loaded.",
)
async def get_readiness(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> ReadinessResponse | JSONResponse:
    """Check MySQL/database reachability safely without exposing credentials."""
    db_connected = check_database_connectivity(request.app.state.db_engine)
    whisper_service = getattr(request.app.state, "whisper_service", None)
    whisper_loaded = bool(whisper_service is not None and whisper_service.is_loaded)

    payload = ReadinessResponse(
        status="ready" if db_connected else "not_ready",
        application=settings.app_name,
        database="connected" if db_connected else "unavailable",
        whisper_loaded=whisper_loaded,
    )
    if not db_connected:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(),
        )
    return payload
