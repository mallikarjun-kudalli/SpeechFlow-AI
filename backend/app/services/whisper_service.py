"""Singleton faster-whisper model management and speech recognition service."""

from dataclasses import dataclass
import logging
from pathlib import Path
import threading
import time
from typing import Union

from fastapi import Request
from faster_whisper import WhisperModel
import numpy as np

from app.core.config import Settings
from app.core.exceptions import (
    ModelInitializationError,
    NoSpeechDetectedError,
    TranscriptionInferenceError,
)
from app.schemas.transcription import validate_language_code

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TranscriptSegment:
    """Timestamped speech segment emitted by faster-whisper."""

    start: float
    end: float
    text: str


@dataclass(frozen=True)
class WhisperTranscriptionResult:
    """Structured result from a faster-whisper inference run."""

    transcription_text: str
    detected_language: str
    language_probability: float
    duration_seconds: float
    processing_time_seconds: float
    segments: tuple[TranscriptSegment, ...] = ()


class WhisperService:
    """Thread-safe singleton wrapper around faster-whisper WhisperModel."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._model: WhisperModel | None = None
        self._load_lock = threading.Lock()
        self._inference_semaphore = threading.Semaphore(
            max(1, settings.whisper_max_concurrent_inferences)
        )

    @property
    def is_loaded(self) -> bool:
        """Return whether the Whisper model instance has been loaded into memory."""
        return self._model is not None

    def load_model(self) -> WhisperModel:
        """Load the configured WhisperModel once in a thread-safe manner."""
        if self._model is not None:
            return self._model

        with self._load_lock:
            if self._model is not None:
                return self._model

            logger.info(
                "Initializing faster-whisper model (size=%s, device=%s, compute_type=%s)",
                self._settings.whisper_model_size,
                self._settings.whisper_device,
                self._settings.whisper_compute_type,
            )
            try:
                model = WhisperModel(
                    self._settings.whisper_model_size,
                    device=self._settings.whisper_device,
                    compute_type=self._settings.whisper_compute_type,
                    cpu_threads=self._settings.whisper_cpu_threads,
                    local_files_only=self._settings.whisper_local_files_only,
                )
                self._model = model
                logger.info(
                    "Loaded faster-whisper model '%s' successfully",
                    self._settings.whisper_model_size,
                )
                return model
            except Exception as exc:
                logger.error(
                    "Failed to initialize faster-whisper model '%s' (%s)",
                    self._settings.whisper_model_size,
                    type(exc).__name__,
                )
                raise ModelInitializationError(
                    "Speech recognition model failed to initialize. "
                    "Verify Whisper configuration and model availability."
                ) from exc

    def _run_inference(
        self,
        audio_input: Union[str, np.ndarray],
        *,
        language: str | None = None,
        duration_hint: float | None = None,
        allow_empty: bool = False,
        beam_size: int = 5,
    ) -> WhisperTranscriptionResult:
        """Execute faster-whisper inference under the concurrency semaphore."""
        normalized_language = (
            validate_language_code(language) if language and language.strip() else "auto"
        )
        whisper_language = None if normalized_language == "auto" else normalized_language

        model = self.load_model()
        start_time = time.perf_counter()

        with self._inference_semaphore:
            try:
                raw_segments, info = model.transcribe(
                    audio_input,
                    language=whisper_language,
                    task="transcribe",
                    beam_size=beam_size,
                    vad_filter=True,
                    vad_parameters={"min_silence_duration_ms": 500},
                )
                collected_segments: list[TranscriptSegment] = []
                for segment in raw_segments:
                    text = (getattr(segment, "text", "") or "").strip()
                    if text:
                        collected_segments.append(
                            TranscriptSegment(
                                start=float(getattr(segment, "start", 0.0) or 0.0),
                                end=float(getattr(segment, "end", 0.0) or 0.0),
                                text=text,
                            )
                        )
            except Exception as exc:
                logger.exception(
                    "Whisper inference failed during audio transcription (%s)",
                    type(exc).__name__,
                )
                raise TranscriptionInferenceError() from exc

        processing_time = round(time.perf_counter() - start_time, 3)
        transcription_text = " ".join(seg.text for seg in collected_segments).strip()

        if not transcription_text and not allow_empty:
            logger.info(
                "No intelligible speech detected (duration=%.2fs, processing_time=%.2fs)",
                duration_hint or 0.0,
                processing_time,
            )
            raise NoSpeechDetectedError()

        detected_language = (
            getattr(info, "language", None) or whisper_language or "unknown"
        ).lower()
        raw_probability = float(getattr(info, "language_probability", 0.0) or 0.0)
        language_probability = round(min(max(raw_probability, 0.0), 1.0), 4)

        raw_duration = float(getattr(info, "duration", 0.0) or 0.0)
        duration_seconds = round(
            raw_duration if raw_duration > 0.0 else (duration_hint or 0.0),
            3,
        )

        logger.info(
            "Completed Whisper transcription (model=%s, language=%s, probability=%.3f, duration=%.2fs, processing_time=%.2fs)",
            self._settings.whisper_model_size,
            detected_language,
            language_probability,
            duration_seconds,
            processing_time,
        )

        return WhisperTranscriptionResult(
            transcription_text=transcription_text,
            detected_language=detected_language,
            language_probability=language_probability,
            duration_seconds=duration_seconds,
            processing_time_seconds=processing_time,
            segments=tuple(collected_segments),
        )

    def transcribe_file(
        self,
        audio_path: Path,
        language: str | None = None,
        duration_hint: float | None = None,
    ) -> WhisperTranscriptionResult:
        """Transcribe an audio file using faster-whisper while preserving the spoken language."""
        return self._run_inference(
            str(audio_path),
            language=language,
            duration_hint=duration_hint,
            allow_empty=False,
        )

    def transcribe_audio_array(
        self,
        audio: np.ndarray,
        *,
        language: str | None = None,
        duration_hint: float | None = None,
        allow_empty: bool = True,
        beam_size: int = 5,
    ) -> WhisperTranscriptionResult:
        """Transcribe an in-memory 16kHz float32 PCM waveform with segment timestamps."""
        if audio.size == 0:
            if not allow_empty:
                raise NoSpeechDetectedError()
            return WhisperTranscriptionResult(
                transcription_text="",
                detected_language=(language or "unknown").lower(),
                language_probability=0.0,
                duration_seconds=0.0,
                processing_time_seconds=0.0,
                segments=(),
            )

        return self._run_inference(
            audio,
            language=language,
            duration_hint=duration_hint,
            allow_empty=allow_empty,
            beam_size=beam_size,
        )


def get_whisper_service(request: Request) -> WhisperService:
    """FastAPI dependency returning the singleton WhisperService instance."""
    return request.app.state.whisper_service
