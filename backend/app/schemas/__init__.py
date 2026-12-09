"""Pydantic schema definitions for SpeechFlow AI."""

from app.schemas.error import ErrorResponse
from app.schemas.health import HealthResponse
from app.schemas.transcription import (
    TranscriptionCreate,
    TranscriptionInferenceResponse,
    TranscriptionListResponse,
    TranscriptionResponse,
    TranscriptionUpdate,
)
from app.schemas.websocket import (
    WsAudioJsonMessage,
    WsErrorEvent,
    WsFinalTranscriptEvent,
    WsPartialTranscriptEvent,
    WsReadyEvent,
    WsStartMessage,
    WsStatusEvent,
    WsStopMessage,
)

__all__ = [
    "ErrorResponse",
    "HealthResponse",
    "TranscriptionCreate",
    "TranscriptionInferenceResponse",
    "TranscriptionListResponse",
    "TranscriptionResponse",
    "TranscriptionUpdate",
    "WsAudioJsonMessage",
    "WsErrorEvent",
    "WsFinalTranscriptEvent",
    "WsPartialTranscriptEvent",
    "WsReadyEvent",
    "WsStartMessage",
    "WsStatusEvent",
    "WsStopMessage",
]
