"""Automated tests for audio upload validation, Whisper service lifecycle, and /transcribe API."""

from collections.abc import Iterator
import io
import math
from pathlib import Path
import struct
from unittest.mock import MagicMock, patch
import wave

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _build_wav_bytes(duration_seconds: float = 0.5, sample_rate: int = 16000) -> bytes:
    """Create a minimal valid PCM WAV byte stream with non-zero sample frames."""
    num_samples = int(duration_seconds * sample_rate)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        # Generate a quiet 440Hz sine wave so PyAV sees valid playable audio frames
        frames = bytearray()
        for i in range(num_samples):
            value = int(4000 * math.sin(2.0 * math.pi * 440.0 * i / sample_rate))
            frames.extend(struct.pack("<h", value))
        wav_file.writeframes(bytes(frames))
    return buffer.getvalue()


def _build_zero_sample_wav_bytes(sample_rate: int = 16000) -> bytes:
    """Create a valid 44-byte WAV header containing zero audio samples."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(b"")
    return buffer.getvalue()


def _init_test_db(db_path: Path) -> str:
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    db_url = f"sqlite:///{db_path.as_posix()}"
    alembic_cfg.cmd_opts = type("Args", (), {"x": [f"db_url={db_url}"]})()
    command.upgrade(alembic_cfg, "head")
    return db_url


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    """Provide an isolated TestClient with Whisper mocked at test boundaries where specified."""
    db_url = _init_test_db(tmp_path / "whisper_test.db")
    settings = Settings(
        environment="test",
        database_url=db_url,
        max_audio_file_size_mb=1,
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def test_transcribe_missing_file_returns_422(client: TestClient) -> None:
    """POST /api/transcriptions/transcribe without an uploaded file must return 422."""
    response = client.post("/api/transcriptions/transcribe")
    assert response.status_code == 422
    assert response.json()["error_code"] == "validation_error"


def test_transcribe_unsupported_extension_returns_415(client: TestClient) -> None:
    """Unsupported file extensions must be rejected with HTTP 415."""
    response = client.post(
        "/api/transcriptions/transcribe",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert response.status_code == 415
    assert response.json()["error_code"] == "unsupported_audio_format"


def test_transcribe_blocked_mime_type_returns_415(client: TestClient) -> None:
    """Audio extensions paired with non-audio MIME types must be rejected with HTTP 415."""
    response = client.post(
        "/api/transcriptions/transcribe",
        files={"file": ("sample.wav", _build_wav_bytes(0.2), "text/plain")},
    )
    assert response.status_code == 415
    assert response.json()["error_code"] == "unsupported_audio_format"


def test_transcribe_empty_audio_file_returns_400(client: TestClient) -> None:
    """Zero-byte audio uploads must be rejected with HTTP 400."""
    response = client.post(
        "/api/transcriptions/transcribe",
        files={"file": ("empty.wav", b"", "audio/wav")},
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "invalid_audio"


def test_transcribe_corrupt_audio_returns_400(client: TestClient) -> None:
    """Unreadable corrupt audio bytes must return HTTP 400 from PyAV validation."""
    response = client.post(
        "/api/transcriptions/transcribe",
        files={"file": ("corrupt.wav", b"not-real-riff-wave-data", "audio/wav")},
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "invalid_audio"


def test_transcribe_zero_sample_wav_returns_400(client: TestClient) -> None:
    """A WAV header containing zero audio samples must return HTTP 400."""
    response = client.post(
        "/api/transcriptions/transcribe",
        files={"file": ("silent_empty.wav", _build_zero_sample_wav_bytes(), "audio/wav")},
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "invalid_audio"


def test_transcribe_oversized_file_returns_413(client: TestClient) -> None:
    """Uploads larger than MAX_AUDIO_FILE_SIZE_MB must return HTTP 413."""
    oversized_payload = b"0" * (1024 * 1024 + 128)
    response = client.post(
        "/api/transcriptions/transcribe",
        files={"file": ("large.wav", oversized_payload, "audio/wav")},
    )
    assert response.status_code == 413
    assert response.json()["error_code"] == "audio_too_large"


def test_transcribe_invalid_language_returns_422(client: TestClient) -> None:
    """Invalid language form values must fail validation cleanly with HTTP 422."""
    response = client.post(
        "/api/transcriptions/transcribe",
        files={"file": ("sample.wav", _build_wav_bytes(0.2), "audio/wav")},
        data={"language": "invalid!lang"},
    )
    assert response.status_code == 422


def test_transcribe_model_initialization_failure_returns_503(client: TestClient) -> None:
    """Whisper model loading failures must return sanitized 503 Service Unavailable."""
    with patch(
        "app.services.whisper_service.WhisperModel",
        side_effect=RuntimeError("Model weights download failed"),
    ):
        response = client.post(
            "/api/transcriptions/transcribe",
            files={"file": ("sample.wav", _build_wav_bytes(0.3), "audio/wav")},
        )

    assert response.status_code == 503
    body = response.json()
    assert body["error_code"] == "whisper_model_unavailable"


def test_transcribe_no_speech_detected_returns_422(client: TestClient) -> None:
    """Audio yielding empty transcript segments must return 422 rather than blank success."""
    mock_model = MagicMock()
    mock_info = MagicMock(language="en", language_probability=0.95, duration=0.4)
    mock_model.transcribe.return_value = (iter([]), mock_info)

    with patch("app.services.whisper_service.WhisperModel", return_value=mock_model):
        response = client.post(
            "/api/transcriptions/transcribe",
            files={"file": ("tone.wav", _build_wav_bytes(0.4), "audio/wav")},
        )

    assert response.status_code == 422
    assert response.json()["error_code"] == "no_speech_detected"


def test_transcribe_returns_structured_response_and_reuses_singleton_model(
    client: TestClient,
) -> None:
    """Mocked unit test: /transcribe decodes real WAV via PyAV, reuses singleton model, and does not save to DB."""
    mock_segment = MagicMock(text=" Hello SpeechFlow AI. ")
    mock_info = MagicMock(language="hi", language_probability=0.9312, duration=0.5)
    mock_model = MagicMock()
    mock_model.transcribe.side_effect = [
        (iter([mock_segment]), mock_info),
        (iter([MagicMock(text="Second test.")]), MagicMock(language="kn", language_probability=0.88, duration=0.5)),
    ]

    with patch("app.services.whisper_service.WhisperModel", return_value=mock_model) as model_cls:
        first = client.post(
            "/api/transcriptions/transcribe",
            files={"file": ("sample.wav", _build_wav_bytes(0.5), "audio/wav")},
            data={"language": "auto"},
        )
        second = client.post(
            "/api/transcriptions/transcribe",
            files={"file": ("sample2.wav", _build_wav_bytes(0.5), "audio/wav")},
            data={"language": "kn"},
        )

    assert first.status_code == 200
    body = first.json()
    assert body["transcription_text"] == "Hello SpeechFlow AI."
    assert body["detected_language"] == "hi"
    assert body["language_probability"] == pytest.approx(0.9312)
    assert body["duration_seconds"] == pytest.approx(0.5)
    assert body["processing_time_seconds"] >= 0.0

    assert second.status_code == 200
    assert second.json()["detected_language"] == "kn"

    # Singleton check: WhisperModel constructor called only once across multiple requests
    assert model_cls.call_count == 1

    # Verify auto maps to language=None and explicit language passes through, with task='transcribe'
    first_call_kwargs = mock_model.transcribe.call_args_list[0].kwargs
    second_call_kwargs = mock_model.transcribe.call_args_list[1].kwargs
    assert first_call_kwargs["language"] is None
    assert first_call_kwargs["task"] == "transcribe"
    assert second_call_kwargs["language"] == "kn"
    assert second_call_kwargs["task"] == "transcribe"

    # Verify /transcribe does NOT auto-save to transcription history
    history = client.get("/api/transcriptions").json()
    assert history["total"] == 0


@pytest.mark.parametrize(
    ("requested_language", "expected_whisper_arg", "segments_text", "expected_joined"),
    [
        ("en", "en", ["Welcome to", "SpeechFlow AI."], "Welcome to SpeechFlow AI."),
        (
            "hi",
            "hi",
            ["नमस्ते,", "यह SpeechFlow AI है।"],
            "नमस्ते, यह SpeechFlow AI है।",
        ),
        (
            "kn",
            "kn",
            ["ನಮಸ್ಕಾರ,", "SpeechFlow AI ಪರೀಕ್ಷೆ."],
            "ನಮಸ್ಕಾರ, SpeechFlow AI ಪರೀಕ್ಷೆ.",
        ),
        (
            "auto",
            None,
            ["Meeting में latency", "कम रखनी है।"],
            "Meeting में latency कम रखनी है।",
        ),
    ],
)
def test_transcribe_preserves_spoken_language_and_unicode_segments(
    client: TestClient,
    requested_language: str,
    expected_whisper_arg: str | None,
    segments_text: list[str],
    expected_joined: str,
) -> None:
    """Multilingual and Hindi-English code-switched segments should preserve original scripts."""
    mock_segments = [MagicMock(text=part) for part in segments_text]
    detected_code = expected_whisper_arg or "hi"
    mock_info = MagicMock(
        language=detected_code,
        language_probability=0.95,
        duration=1.2,
    )
    mock_model = MagicMock()
    mock_model.transcribe.return_value = (iter(mock_segments), mock_info)

    with patch("app.services.whisper_service.WhisperModel", return_value=mock_model):
        response = client.post(
            "/api/transcriptions/transcribe",
            files={"file": ("multilingual.wav", _build_wav_bytes(0.5), "audio/wav")},
            data={"language": requested_language},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["transcription_text"] == expected_joined
    assert body["detected_language"] == detected_code
    call_kwargs = mock_model.transcribe.call_args.kwargs
    assert call_kwargs["language"] == expected_whisper_arg
    assert call_kwargs["task"] == "transcribe"
