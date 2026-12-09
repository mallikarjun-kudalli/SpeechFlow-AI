"""Near-real-time WebSocket audio streaming session management and rolling-window inference."""

from dataclasses import dataclass
import logging
from pathlib import Path
import re
import tempfile
import threading
import time

from app.core.config import Settings
from app.core.exceptions import AudioTooLargeError, AudioValidationError
from app.services import audio_service
from app.services.whisper_service import WhisperService

logger = logging.getLogger(__name__)

_PUNCT_STRIP_RE = re.compile(r"^[^\w]+|[^\w]+$", re.UNICODE)
MIN_FIRST_INFER_SAMPLES = int(0.5 * audio_service.WHISPER_SAMPLE_RATE)


def _normalize_word_token(word: str) -> str:
    return _PUNCT_STRIP_RE.sub("", word).lower()


def merge_transcript_text(committed: str, candidate: str) -> str:
    """Merge a committed transcript prefix with a rolling-window candidate while removing overlap duplicates."""
    committed_clean = committed.strip()
    candidate_clean = candidate.strip()

    if not committed_clean:
        return candidate_clean
    if not candidate_clean:
        return committed_clean

    committed_words = committed_clean.split()
    candidate_words = candidate_clean.split()
    max_overlap = min(len(committed_words), len(candidate_words), 10)

    overlap_size = 0
    for k in range(max_overlap, 0, -1):
        tail_tokens = [_normalize_word_token(w) for w in committed_words[-k:]]
        head_tokens = [_normalize_word_token(w) for w in candidate_words[:k]]
        if any(tail_tokens) and tail_tokens == head_tokens:
            overlap_size = k
            break

    remainder = candidate_words[overlap_size:]
    if not remainder:
        return committed_clean

    return f"{committed_clean} {' '.join(remainder)}"


@dataclass(frozen=True)
class PartialTranscriptUpdate:
    """Incremental rolling transcript result returned while a session is active."""

    text: str
    committed_text: str
    partial_text: str
    detected_language: str
    language_probability: float
    duration_seconds: float
    processing_time_seconds: float


@dataclass(frozen=True)
class FinalTranscriptResult:
    """Complete transcript result produced when a streaming session finishes."""

    text: str
    detected_language: str
    language_probability: float
    duration_seconds: float
    processing_time_seconds: float


class StreamingSessionManager:
    """Tracks active WebSocket transcription sessions to protect CPU and RAM limits."""

    def __init__(self, max_concurrent_sessions: int) -> None:
        self._max_concurrent_sessions = max(1, max_concurrent_sessions)
        self._active_sessions: set[str] = set()
        self._lock = threading.Lock()

    @property
    def active_session_count(self) -> int:
        """Return the number of active recording sessions."""
        with self._lock:
            return len(self._active_sessions)

    def acquire_session(self, session_id: str) -> bool:
        """Reserve a concurrent streaming slot, or return False if capacity is reached."""
        with self._lock:
            if len(self._active_sessions) >= self._max_concurrent_sessions:
                return False
            self._active_sessions.add(session_id)
            return True

    def release_session(self, session_id: str) -> None:
        """Release a session slot cleanly."""
        with self._lock:
            self._active_sessions.discard(session_id)


class StreamingTranscriptionSession:
    """Per-connection isolated streaming buffer and rolling Whisper coordinator."""

    def __init__(
        self,
        *,
        session_id: str,
        language: str,
        mime_type: str,
        settings: Settings,
    ) -> None:
        self.session_id = session_id
        self.language = language
        self.mime_type = mime_type
        self._settings = settings

        ext = audio_service.resolve_extension_for_mime_type(mime_type)
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f"speechflow_ws_{session_id[:8]}_",
            suffix=ext,
            delete=False,
        ) as tmp_file:
            self._temp_file_path: Path | None = Path(tmp_file.name)

        self._bytes_received = 0
        self._started_monotonic = time.monotonic()
        self._committed_text = ""
        self._committed_sample_idx = 0
        self._last_inferred_sample_idx = 0
        self._last_detected_language = "unknown" if language == "auto" else language
        self._last_language_probability = 0.0
        self._closed = False

    @property
    def bytes_received(self) -> int:
        return self._bytes_received

    @property
    def elapsed_wall_seconds(self) -> float:
        return time.monotonic() - self._started_monotonic

    def append_chunk(self, chunk: bytes) -> None:
        """Validate and append an incoming audio chunk to the session temp file."""
        if self._closed or self._temp_file_path is None:
            raise AudioValidationError("Streaming session is already closed.")
        if not chunk:
            return
        if len(chunk) > self._settings.ws_max_chunk_bytes:
            raise AudioTooLargeError(
                "Audio chunk exceeds the maximum allowed WebSocket chunk size."
            )
        if self._bytes_received + len(chunk) > self._settings.ws_max_session_bytes:
            raise AudioTooLargeError(
                "Session audio exceeds the maximum allowed recording buffer size."
            )

        with self._temp_file_path.open("ab") as stream_file:
            stream_file.write(chunk)
        self._bytes_received += len(chunk)

    def _decode_current_audio(self) -> tuple[audio_service.np.ndarray, float]:
        if self._temp_file_path is None or self._bytes_received == 0:
            return audio_service.np.empty(0, dtype=audio_service.np.float32), 0.0
        return audio_service.decode_audio_to_pcm16k(self._temp_file_path)

    def process_incremental(
        self, whisper_service: WhisperService
    ) -> tuple[PartialTranscriptUpdate | None, bool]:
        """Decode accumulated stream and transcribe rolling window if enough new audio arrived.

        Returns (partial_update_or_none, max_duration_reached).
        """
        pcm_audio, total_duration = self._decode_current_audio()
        total_samples = int(pcm_audio.shape[0])
        max_samples = (
            self._settings.ws_max_session_duration_seconds
            * audio_service.WHISPER_SAMPLE_RATE
        )
        max_duration_reached = total_samples >= max_samples

        infer_step_samples = int(
            self._settings.ws_infer_interval_seconds * audio_service.WHISPER_SAMPLE_RATE
        )
        new_samples = total_samples - self._last_inferred_sample_idx
        if (
            total_samples < MIN_FIRST_INFER_SAMPLES
            or (new_samples < infer_step_samples and not max_duration_reached)
        ):
            return None, max_duration_reached

        overlap_samples = int(
            self._settings.ws_overlap_seconds * audio_service.WHISPER_SAMPLE_RATE
        )
        rolling_window_samples = int(
            self._settings.ws_rolling_window_seconds * audio_service.WHISPER_SAMPLE_RATE
        )

        window_start_sample = max(0, self._committed_sample_idx - overlap_samples)
        window_audio = pcm_audio[window_start_sample:]
        window_duration = window_audio.shape[0] / audio_service.WHISPER_SAMPLE_RATE

        result = whisper_service.transcribe_audio_array(
            window_audio,
            language=self.language,
            duration_hint=window_duration,
            allow_empty=True,
            beam_size=1,
        )
        self._last_inferred_sample_idx = total_samples
        if result.detected_language and result.detected_language != "unknown":
            self._last_detected_language = result.detected_language
            self._last_language_probability = result.language_probability

        overlap_offset_seconds = (
            self._committed_sample_idx - window_start_sample
        ) / audio_service.WHISPER_SAMPLE_RATE

        # Once active window grows past WS_ROLLING_WINDOW_SECONDS, commit stable prefix
        # or advance past leading silence so the active window remains bounded.
        if window_audio.shape[0] > rolling_window_samples:
            commit_cutoff_seconds = max(
                overlap_offset_seconds + 0.25,
                window_duration - self._settings.ws_overlap_seconds,
            )
            if result.segments:
                stable_segments = [
                    seg
                    for seg in result.segments
                    if seg.end <= commit_cutoff_seconds and seg.end > overlap_offset_seconds
                ]
                tail_segments = [
                    seg for seg in result.segments if seg.end > commit_cutoff_seconds
                ]

                if stable_segments:
                    newly_committed = " ".join(seg.text for seg in stable_segments)
                    self._committed_text = merge_transcript_text(
                        self._committed_text, newly_committed
                    )
                    self._committed_sample_idx = window_start_sample + int(
                        stable_segments[-1].end * audio_service.WHISPER_SAMPLE_RATE
                    )
                    partial_tail = " ".join(seg.text for seg in tail_segments)
                    full_text = merge_transcript_text(self._committed_text, partial_tail)
                else:
                    partial_tail = result.transcription_text
                    full_text = merge_transcript_text(self._committed_text, partial_tail)
            else:
                self._committed_sample_idx = max(
                    self._committed_sample_idx,
                    window_start_sample
                    + int(
                        max(0.0, window_duration - self._settings.ws_overlap_seconds)
                        * audio_service.WHISPER_SAMPLE_RATE
                    ),
                )
                partial_tail = ""
                full_text = self._committed_text
        else:
            partial_tail = result.transcription_text
            full_text = merge_transcript_text(self._committed_text, partial_tail)

        update = PartialTranscriptUpdate(
            text=full_text,
            committed_text=self._committed_text,
            partial_text=partial_tail,
            detected_language=self._last_detected_language,
            language_probability=self._last_language_probability,
            duration_seconds=total_duration,
            processing_time_seconds=result.processing_time_seconds,
        )
        return update, max_duration_reached

    def finalize(self, whisper_service: WhisperService) -> FinalTranscriptResult:
        """Run a final Whisper inference pass over any trailing audio and return complete text."""
        if self._bytes_received == 0:
            return FinalTranscriptResult(
                text="",
                detected_language=self._last_detected_language,
                language_probability=0.0,
                duration_seconds=0.0,
                processing_time_seconds=0.0,
            )

        pcm_audio, total_duration = self._decode_current_audio()
        if pcm_audio.size == 0:
            return FinalTranscriptResult(
                text=self._committed_text,
                detected_language=self._last_detected_language,
                language_probability=self._last_language_probability,
                duration_seconds=0.0,
                processing_time_seconds=0.0,
            )

        overlap_samples = int(
            self._settings.ws_overlap_seconds * audio_service.WHISPER_SAMPLE_RATE
        )
        window_start_sample = max(0, self._committed_sample_idx - overlap_samples)
        tail_audio = pcm_audio[window_start_sample:]
        tail_duration = tail_audio.shape[0] / audio_service.WHISPER_SAMPLE_RATE

        result = whisper_service.transcribe_audio_array(
            tail_audio,
            language=self.language,
            duration_hint=tail_duration,
            allow_empty=True,
            beam_size=5,
        )
        final_text = merge_transcript_text(
            self._committed_text, result.transcription_text
        )

        detected_language = (
            result.detected_language
            if result.detected_language and result.detected_language != "unknown"
            else self._last_detected_language
        )
        language_probability = (
            result.language_probability
            if result.transcription_text
            else self._last_language_probability
        )

        return FinalTranscriptResult(
            text=final_text,
            detected_language=detected_language,
            language_probability=language_probability,
            duration_seconds=total_duration,
            processing_time_seconds=result.processing_time_seconds,
        )

    def cleanup(self) -> None:
        """Clean up temporary audio storage and mark session closed."""
        if self._closed:
            return
        self._closed = True
        temp_path = self._temp_file_path
        self._temp_file_path = None
        audio_service.cleanup_temp_file(temp_path)
