"""Audio upload validation, safe temporary storage, and PyAV decoding verification."""

import logging
from pathlib import Path
import tempfile

import av
from av import error as av_error
from fastapi import UploadFile
import numpy as np

from app.core.exceptions import (
    AudioTooLargeError,
    AudioValidationError,
    UnsupportedAudioFormatError,
)

logger = logging.getLogger(__name__)

UPLOAD_CHUNK_SIZE_BYTES = 64 * 1024  # 64 KiB
WHISPER_SAMPLE_RATE = 16000

ALLOWED_AUDIO_EXTENSIONS: frozenset[str] = frozenset(
    {".wav", ".mp3", ".m4a", ".webm", ".ogg", ".flac"}
)

MIME_EXTENSION_MAP: dict[str, str] = {
    "audio/webm": ".webm",
    "video/webm": ".webm",
    "audio/ogg": ".ogg",
    "application/ogg": ".ogg",
    "audio/mp4": ".m4a",
    "audio/m4a": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/aac": ".m4a",
    "audio/wav": ".wav",
    "audio/wave": ".wav",
    "audio/x-wav": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/flac": ".flac",
    "audio/x-flac": ".flac",
}

BLOCKED_MIME_PREFIXES: tuple[str, ...] = (
    "text/",
    "image/",
    "application/pdf",
    "application/json",
    "application/zip",
    "application/x-msdownload",
)


def validate_audio_filename(filename: str | None) -> str:
    """Validate uploaded filename and return its normalized lowercase audio extension."""
    if not filename or not filename.strip():
        raise AudioValidationError("Uploaded audio file must include a filename.")

    ext = Path(filename).suffix.lower()
    if not ext or ext not in ALLOWED_AUDIO_EXTENSIONS:
        supported = ", ".join(sorted(ALLOWED_AUDIO_EXTENSIONS))
        raise UnsupportedAudioFormatError(
            f"Unsupported audio format '{ext or 'unknown'}'. "
            f"Supported formats: {supported}."
        )
    return ext


def validate_audio_content_type(content_type: str | None) -> None:
    """Reject blatantly non-audio media types while tolerating generic binary uploads."""
    if not content_type:
        return

    normalized = content_type.split(";", 1)[0].strip().lower()
    if not normalized:
        return

    if normalized.startswith(BLOCKED_MIME_PREFIXES):
        raise UnsupportedAudioFormatError(
            f"Unsupported media type '{normalized}'. Please upload a valid audio file."
        )


def resolve_extension_for_mime_type(mime_type: str | None) -> str:
    """Map a browser MediaRecorder MIME type to a supported audio container extension."""
    if not mime_type or not mime_type.strip():
        return ".webm"

    base_mime = mime_type.split(";", 1)[0].strip().lower()
    if base_mime in MIME_EXTENSION_MAP:
        return MIME_EXTENSION_MAP[base_mime]

    raise UnsupportedAudioFormatError(
        f"Unsupported streaming audio MIME type '{base_mime}'. "
        "Supported types include audio/webm, audio/ogg, audio/mp4, audio/wav, audio/mpeg, and audio/flac."
    )


async def save_upload_to_temp_file(
    upload_file: UploadFile,
    max_size_bytes: int,
) -> Path:
    """Stream an uploaded audio file to a temporary file while enforcing size and emptiness checks."""
    ext = validate_audio_filename(upload_file.filename)
    validate_audio_content_type(upload_file.content_type)

    temp_path: Path | None = None
    total_bytes = 0

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix="speechflow_audio_",
            suffix=ext,
            delete=False,
        ) as tmp_file:
            temp_path = Path(tmp_file.name)

            while True:
                chunk = await upload_file.read(UPLOAD_CHUNK_SIZE_BYTES)
                if not chunk:
                    break

                total_bytes += len(chunk)
                if total_bytes > max_size_bytes:
                    max_mb = max_size_bytes // (1024 * 1024)
                    raise AudioTooLargeError(
                        f"Uploaded audio file exceeds the maximum allowed size of {max_mb} MB."
                    )

                tmp_file.write(chunk)
    except Exception:
        cleanup_temp_file(temp_path)
        raise

    if total_bytes == 0:
        cleanup_temp_file(temp_path)
        raise AudioValidationError("Uploaded audio file is empty.")

    return temp_path


def inspect_and_validate_audio(file_path: Path) -> float:
    """Decode audio stream metadata and samples via PyAV and return duration in seconds."""
    try:
        with av.open(str(file_path)) as container:
            if not container.streams.audio:
                raise AudioValidationError(
                    "Uploaded file does not contain a playable audio stream."
                )

            total_samples = 0
            decoded_duration = 0.0

            for frame in container.decode(audio=0):
                if frame.samples > 0:
                    total_samples += frame.samples
                    if frame.sample_rate and frame.sample_rate > 0:
                        decoded_duration += frame.samples / frame.sample_rate

            if total_samples <= 0 or decoded_duration <= 0.0:
                raise AudioValidationError("Uploaded audio file contains no playable audio.")

            return round(decoded_duration, 3)
    except AudioValidationError:
        raise
    except (av_error.FFmpegError, OSError, ValueError) as exc:
        logger.warning("Audio decoding failed for upload (%s)", type(exc).__name__)
        raise AudioValidationError(
            "Unable to decode audio file. Please upload a valid WAV, MP3, M4A, WebM, OGG, or FLAC file."
        ) from exc


def decode_audio_to_pcm16k(file_path: Path) -> tuple[np.ndarray, float]:
    """Decode a complete or growing audio container into 16kHz mono float32 PCM samples."""
    resampler = av.audio.resampler.AudioResampler(
        format="s16",
        layout="mono",
        rate=WHISPER_SAMPLE_RATE,
    )
    chunks: list[np.ndarray] = []

    try:
        with av.open(str(file_path), mode="r") as container:
            if not container.streams.audio:
                raise AudioValidationError("Audio stream does not contain any audio track.")

            frames = container.decode(audio=0)
            iterator = iter(frames)
            while True:
                try:
                    frame = next(iterator)
                except StopIteration:
                    break
                except (av_error.InvalidDataError, av_error.EOFError):
                    # Partial trailing packets can occur on active MediaRecorder streams.
                    break

                for resampled in resampler.resample(frame):
                    chunks.append(resampled.to_ndarray().reshape(-1))

            for flushed in resampler.resample(None):
                chunks.append(flushed.to_ndarray().reshape(-1))
    except AudioValidationError:
        raise
    except (av_error.FFmpegError, OSError, ValueError) as exc:
        logger.warning("Streaming audio decode failed (%s)", type(exc).__name__)
        raise AudioValidationError("Unable to decode streaming audio chunk.") from exc

    if not chunks:
        return np.empty(0, dtype=np.float32), 0.0

    pcm_int16 = np.concatenate(chunks)
    audio_float32 = pcm_int16.astype(np.float32) / 32768.0
    duration_seconds = round(audio_float32.shape[0] / WHISPER_SAMPLE_RATE, 3)
    return audio_float32, duration_seconds


def cleanup_temp_file(file_path: Path | None) -> None:
    """Safely remove a temporary audio file if it exists."""
    if file_path is None:
        return
    try:
        file_path.unlink(missing_ok=True)
    except OSError as exc:
        logger.warning("Failed to remove temporary file %s (%s)", file_path.name, exc)
