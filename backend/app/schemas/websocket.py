"""Pydantic message schemas for the WebSocket transcription protocol."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.transcription import validate_language_code


class WsStartMessage(BaseModel):
    """Client initialization message starting a recording session."""

    type: Literal["start"]
    language: str = Field(default="auto", min_length=2, max_length=32)
    mime_type: str | None = Field(default=None, max_length=128)

    @field_validator("language")
    @classmethod
    def normalize_language(cls, value: str) -> str:
        """Normalize and validate requested spoken language code."""
        return validate_language_code(value)


class WsAudioJsonMessage(BaseModel):
    """Optional JSON-encoded base64 audio chunk message (binary frames preferred)."""

    type: Literal["audio"]
    data: str = Field(min_length=1)


class WsStopMessage(BaseModel):
    """Client stop message finalizing the recording session."""

    type: Literal["stop"]


class WsReadyEvent(BaseModel):
    """Server confirmation sent once session initialization succeeds."""

    type: Literal["ready"] = "ready"
    session_id: str
    language: str
    mime_type: str
    chunk_interval_ms: int
    max_duration_seconds: int


class WsStatusEvent(BaseModel):
    """Server lifecycle status notification."""

    type: Literal["status"] = "status"
    session_id: str
    status: Literal["recording", "processing", "stopping", "completed"]
    message: str


class WsPartialTranscriptEvent(BaseModel):
    """Incremental rolling-window transcript update sent during active recording."""

    type: Literal["partial_transcript"] = "partial_transcript"
    session_id: str
    text: str
    committed_text: str
    partial_text: str
    detected_language: str
    language_probability: float
    duration_seconds: float
    processing_time_seconds: float


class WsFinalTranscriptEvent(BaseModel):
    """Complete deduplicated transcript emitted when recording finishes."""

    type: Literal["final_transcript"] = "final_transcript"
    session_id: str
    text: str
    detected_language: str
    language_probability: float
    duration_seconds: float
    processing_time_seconds: float


class WsErrorEvent(BaseModel):
    """Structured non-sensitive WebSocket error event."""

    type: Literal["error"] = "error"
    session_id: str | None = None
    error_code: str
    detail: str
