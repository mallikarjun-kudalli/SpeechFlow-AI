"""Health check response schema."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    """Response payload for the service health endpoint."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "healthy",
                "application": "SpeechFlow AI",
            }
        }
    )

    status: Literal["healthy"] = Field(
        default="healthy",
        description="Operational status of the backend service.",
    )
    application: str = Field(
        default="SpeechFlow AI",
        description="Display name of the application.",
    )


class ReadinessResponse(BaseModel):
    """Response payload for database-aware readiness probes."""

    status: Literal["ready", "not_ready"] = Field(
        description="Overall readiness state for handling database-backed requests.",
    )
    application: str = Field(
        default="SpeechFlow AI",
        description="Display name of the application.",
    )
    database: Literal["connected", "unavailable"] = Field(
        description="Current MySQL/SQLAlchemy database connectivity state.",
    )
    whisper_loaded: bool = Field(
        description="Whether the Whisper model is already loaded into memory.",
    )
