"""Pydantic schemas for transcription API requests and responses."""

from datetime import datetime, timezone
import math
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

LANGUAGE_CODE_PATTERN = re.compile(r"^[a-z]{2,10}(-[a-z0-9]{2,10})?$")


def _clean_required_text(value: str, field_label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_label} cannot be empty or whitespace only.")
    return cleaned


def validate_language_code(value: str) -> str:
    """Normalize and validate an ISO-like language code or 'auto'."""
    cleaned = value.strip().lower()
    if not LANGUAGE_CODE_PATTERN.match(cleaned):
        raise ValueError(
            "Language must be a valid language code such as 'auto', 'en', 'hi', or 'kn'."
        )
    return cleaned


def _validate_duration(value: float) -> float:
    if not math.isfinite(value):
        raise ValueError("Duration must be a finite number.")
    if value < 0:
        raise ValueError("Duration cannot be negative.")
    return value


class TranscriptionCreate(BaseModel):
    """Payload for creating and persisting a new transcription."""

    title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Human-readable title for the transcription session.",
    )
    transcription_text: str = Field(
        ...,
        min_length=1,
        description="Non-empty transcription text content.",
    )
    language: str = Field(
        default="auto",
        min_length=2,
        max_length=32,
        description="Detected or selected language code (e.g., auto, en, hi, kn).",
    )
    duration_seconds: float = Field(
        default=0.0,
        ge=0.0,
        le=86400.0,
        description="Audio duration in seconds.",
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        """Ensure title contains meaningful non-whitespace characters."""
        return _clean_required_text(value, "Title")

    @field_validator("transcription_text")
    @classmethod
    def validate_transcription_text(cls, value: str) -> str:
        """Ensure transcription text contains meaningful non-whitespace characters."""
        return _clean_required_text(value, "Transcription text")

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str) -> str:
        """Normalize and validate the language code."""
        return validate_language_code(value)

    @field_validator("duration_seconds")
    @classmethod
    def validate_duration_seconds(cls, value: float) -> float:
        """Ensure duration is finite and non-negative."""
        return _validate_duration(value)


class TranscriptionUpdate(BaseModel):
    """Payload for updating a transcription's title and text (with optional metadata)."""

    title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Updated title for the transcription.",
    )
    transcription_text: str = Field(
        ...,
        min_length=1,
        description="Updated transcription text content.",
    )
    language: str | None = Field(
        default=None,
        min_length=2,
        max_length=32,
        description="Optional updated language code.",
    )
    duration_seconds: float | None = Field(
        default=None,
        ge=0.0,
        le=86400.0,
        description="Optional updated audio duration in seconds.",
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        """Ensure updated title contains meaningful non-whitespace characters."""
        return _clean_required_text(value, "Title")

    @field_validator("transcription_text")
    @classmethod
    def validate_transcription_text(cls, value: str) -> str:
        """Ensure updated transcription text contains meaningful non-whitespace characters."""
        return _clean_required_text(value, "Transcription text")

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str | None) -> str | None:
        """Normalize and validate optional language code."""
        if value is None:
            return None
        return validate_language_code(value)

    @field_validator("duration_seconds")
    @classmethod
    def validate_duration_seconds(cls, value: float | None) -> float | None:
        """Ensure optional duration is finite and non-negative."""
        if value is None:
            return None
        return _validate_duration(value)


class TranscriptionResponse(BaseModel):
    """Serialized transcription record returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    transcription_text: str
    language: str
    duration_seconds: float
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at", mode="after")
    @classmethod
    def ensure_utc_timezone(cls, value: datetime) -> datetime:
        """Normalize naive database timestamps to explicit UTC."""
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class TranscriptionListResponse(BaseModel):
    """Paginated collection of transcription history records."""

    items: list[TranscriptionResponse]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_pages: int = Field(ge=0)


class TranscriptionInferenceResponse(BaseModel):
    """Response payload returned by the Whisper speech-to-text endpoint."""

    transcription_text: str = Field(description="Recognized speech transcript.")
    detected_language: str = Field(description="Detected or requested spoken language code.")
    language_probability: float = Field(
        ge=0.0,
        le=1.0,
        description="Model confidence probability for the detected language.",
    )
    duration_seconds: float = Field(
        ge=0.0,
        description="Decoded audio duration in seconds.",
    )
    processing_time_seconds: float = Field(
        ge=0.0,
        description="End-to-end Whisper inference processing time in seconds.",
    )
