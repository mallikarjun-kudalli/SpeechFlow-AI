"""Automated tests for WebSocket near-real-time transcription and resource cleanup."""

from collections.abc import Iterator
import base64
import io
import math
from pathlib import Path
import struct
import tempfile
from unittest.mock import MagicMock, patch

from alembic import command
from alembic.config import Config
import av
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
import numpy as np
import pytest

from app.core.config import Settings
from app.main import create_app
from app.routes.transcriptions import _is_websocket_origin_allowed
from app.services.streaming_service import (
    StreamingTranscriptionSession,
    merge_transcript_text,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _build_webm_opus_bytes(duration_seconds: float = 2.6, sample_rate: int = 48000) -> bytes:
    """Create a valid WebM Opus audio byte stream in memory for streaming tests."""
    num_samples = int(duration_seconds * sample_rate)
    t = np.arange(num_samples, dtype=np.float32) / sample_rate
    pcm = (0.2 * np.sin(2.0 * np.pi * 440.0 * t) * 32767.0).astype(np.int16)

    buffer = io.BytesIO()
    with av.open(buffer, mode="w", format="webm") as container:
        stream = container.add_stream("libopus", rate=sample_rate)
        stream.layout = "mono"
        frame_size = 960  # 20ms at 48kHz
        for start in range(0, len(pcm), frame_size):
            chunk = pcm[start : start + frame_size]
            if len(chunk) < frame_size:
                chunk = np.pad(chunk, (0, frame_size - len(chunk)))
            frame = av.AudioFrame.from_ndarray(chunk.reshape(1, -1), format="s16", layout="mono")
            frame.sample_rate = sample_rate
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode(None):
            container.mux(packet)
    return buffer.getvalue()


def _init_test_db(db_path: Path) -> str:
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    db_url = f"sqlite:///{db_path.as_posix()}"
    alembic_cfg.cmd_opts = type("Args", (), {"x": [f"db_url={db_url}"]})()
    command.upgrade(alembic_cfg, "head")
    return db_url


def _build_app(tmp_path: Path, **overrides: object) -> object:
    db_url = _init_test_db(tmp_path / "ws_test.db")
    params: dict[str, object] = {
        "environment": "test",
        "database_url": db_url,
        "ws_infer_interval_seconds": 1.0,
        "ws_rolling_window_seconds": 4.0,
        "ws_overlap_seconds": 1.0,
        "ws_max_concurrent_sessions": 2,
    }
    params.update(overrides)
    return create_app(Settings(**params))  # type: ignore[arg-type]


def _count_ws_temp_files() -> int:
    tmp_dir = Path(tempfile.gettempdir())
    return len(list(tmp_dir.glob("speechflow_ws_*")))


def test_merge_transcript_text_deduplicates_boundary_overlap() -> None:
    """Overlap merger should avoid repeating overlapping boundary words."""
    assert merge_transcript_text("", "Hello SpeechFlow") == "Hello SpeechFlow"
    assert (
        merge_transcript_text("Hello welcome to SpeechFlow", "to SpeechFlow AI today.")
        == "Hello welcome to SpeechFlow AI today."
    )
    assert (
        merge_transcript_text("Testing audio stream,", "audio stream, works cleanly.")
        == "Testing audio stream, works cleanly."
    )


def test_websocket_connection_and_initialization_success(tmp_path: Path) -> None:
    """Valid 'start' message should return 'ready' and 'recording' status, then clean up on close."""
    app = _build_app(tmp_path)
    before_files = _count_ws_temp_files()

    with TestClient(app) as client:
        with client.websocket_connect("/api/transcriptions/ws") as ws:
            ws.send_json({"type": "start", "language": "auto", "mime_type": "audio/webm;codecs=opus"})
            ready = ws.receive_json()
            status_msg = ws.receive_json()

            assert ready["type"] == "ready"
            assert ready["language"] == "auto"
            assert ready["mime_type"] == "audio/webm;codecs=opus"
            assert ready["session_id"]
            assert status_msg["type"] == "status"
            assert status_msg["status"] == "recording"
            assert app.state.streaming_session_manager.active_session_count == 1

    assert app.state.streaming_session_manager.active_session_count == 0
    assert _count_ws_temp_files() == before_files


@pytest.mark.parametrize(
    "bad_payload,expected_code",
    [
        ("not-json", "invalid_start_message"),
        ('{"type": "stop"}', "invalid_start_message"),
        ('{"type": "start", "language": "bad!lang"}', "invalid_start_message"),
        ('{"type": "start", "language": "en", "mime_type": "text/plain"}', "unsupported_audio_format"),
    ],
)
def test_websocket_invalid_initialization_messages(
    tmp_path: Path, bad_payload: str, expected_code: str
) -> None:
    """Malformed or invalid 'start' messages must return an error event and release session."""
    app = _build_app(tmp_path)
    with TestClient(app) as client:
        with client.websocket_connect("/api/transcriptions/ws") as ws:
            ws.send_text(bad_payload)
            err = ws.receive_json()
            assert err["type"] == "error"
            assert err["error_code"] == expected_code

    assert app.state.streaming_session_manager.active_session_count == 0


def test_websocket_rejects_binary_audio_before_start(tmp_path: Path) -> None:
    """Sending binary audio chunks before 'start' must return session_not_started."""
    app = _build_app(tmp_path)
    with TestClient(app) as client:
        with client.websocket_connect("/api/transcriptions/ws") as ws:
            ws.send_bytes(b"premature-audio")
            err = ws.receive_json()
            assert err["type"] == "error"
            assert err["error_code"] == "session_not_started"


def test_websocket_streams_audio_chunks_and_returns_final_transcript(
    tmp_path: Path,
) -> None:
    """Mocked Whisper unit test: streaming WebM chunks emits partial_transcript and final_transcript without saving to DB."""
    app = _build_app(tmp_path)
    webm_bytes = _build_webm_opus_bytes(duration_seconds=2.6)
    split_point = len(webm_bytes) // 2

    mock_model = MagicMock()
    mock_model.transcribe.side_effect = [
        (
            iter([MagicMock(start=0.0, end=1.2, text=" Hello from ")]),
            MagicMock(language="en", language_probability=0.98, duration=1.3),
        ),
        (
            iter([MagicMock(start=0.0, end=2.4, text=" Hello from SpeechFlow AI. ")]),
            MagicMock(language="en", language_probability=0.99, duration=2.6),
        ),
        (
            iter([MagicMock(start=0.0, end=2.4, text=" Hello from SpeechFlow AI. ")]),
            MagicMock(language="en", language_probability=0.99, duration=2.6),
        ),
    ]

    before_files = _count_ws_temp_files()
    with patch("app.services.whisper_service.WhisperModel", return_value=mock_model) as model_cls:
        with TestClient(app) as client:
            with client.websocket_connect("/api/transcriptions/ws") as ws:
                ws.send_json({"type": "start", "language": "auto", "mime_type": "audio/webm;codecs=opus"})
                assert ws.receive_json()["type"] == "ready"
                assert ws.receive_json()["type"] == "status"

                ws.send_bytes(webm_bytes[:split_point])
                partial_1 = ws.receive_json()
                assert partial_1["type"] == "partial_transcript"
                assert partial_1["text"] == "Hello from"
                assert partial_1["detected_language"] == "en"

                ws.send_bytes(webm_bytes[split_point:])
                partial_2 = ws.receive_json()
                assert partial_2["type"] == "partial_transcript"
                assert partial_2["text"] == "Hello from SpeechFlow AI."

                ws.send_json({"type": "stop"})
                processing_status = ws.receive_json()
                assert processing_status["type"] == "status"
                assert processing_status["status"] == "processing"

                final_msg = ws.receive_json()
                assert final_msg["type"] == "final_transcript"
                assert final_msg["text"] == "Hello from SpeechFlow AI."
                assert final_msg["detected_language"] == "en"
                assert final_msg["duration_seconds"] > 2.0

                completed_status = ws.receive_json()
                assert completed_status["type"] == "status"
                assert completed_status["status"] == "completed"

            # Verify singleton WhisperModel loaded once and DB untouched
            assert model_cls.call_count == 1
            history = client.get("/api/transcriptions").json()
            assert history["total"] == 0

    assert app.state.streaming_session_manager.active_session_count == 0
    assert _count_ws_temp_files() == before_files


def test_websocket_rejects_corrupt_and_empty_audio_chunks(tmp_path: Path) -> None:
    """Empty chunks must emit an error; corrupt un-decodable bytes must terminate cleanly."""
    app = _build_app(tmp_path)
    before_files = _count_ws_temp_files()

    with TestClient(app) as client:
        with client.websocket_connect("/api/transcriptions/ws") as ws:
            ws.send_json({"type": "start", "language": "en", "mime_type": "audio/webm"})
            assert ws.receive_json()["type"] == "ready"
            assert ws.receive_json()["type"] == "status"

            ws.send_bytes(b"")
            empty_err = ws.receive_json()
            assert empty_err["type"] == "error"
            assert empty_err["error_code"] == "invalid_audio"

            ws.send_bytes(b"corrupt-non-webm-payload")
            decode_err = ws.receive_json()
            assert decode_err["type"] == "error"
            assert decode_err["error_code"] == "invalid_audio"

    assert app.state.streaming_session_manager.active_session_count == 0
    assert _count_ws_temp_files() == before_files


def test_websocket_enforces_chunk_size_limit(tmp_path: Path) -> None:
    """Chunks larger than ws_max_chunk_bytes must return audio_too_large and clean up."""
    app = _build_app(tmp_path, ws_max_chunk_bytes=16384)
    with TestClient(app) as client:
        with client.websocket_connect("/api/transcriptions/ws") as ws:
            ws.send_json({"type": "start", "language": "en", "mime_type": "audio/webm"})
            assert ws.receive_json()["type"] == "ready"
            assert ws.receive_json()["type"] == "status"

            ws.send_bytes(b"x" * 20000)
            err = ws.receive_json()
            assert err["type"] == "error"
            assert err["error_code"] == "audio_too_large"

    assert app.state.streaming_session_manager.active_session_count == 0


def test_websocket_handles_unexpected_disconnect_and_cleans_resources(
    tmp_path: Path,
) -> None:
    """Abruptly disconnecting after sending audio chunks must release session and remove temp files."""
    app = _build_app(tmp_path)
    webm_bytes = _build_webm_opus_bytes(duration_seconds=0.4)
    before_files = _count_ws_temp_files()

    with TestClient(app) as client:
        with client.websocket_connect("/api/transcriptions/ws") as ws:
            ws.send_json({"type": "start", "language": "en", "mime_type": "audio/webm"})
            assert ws.receive_json()["type"] == "ready"
            assert ws.receive_json()["type"] == "status"
            ws.send_bytes(webm_bytes)

    assert app.state.streaming_session_manager.active_session_count == 0
    assert _count_ws_temp_files() == before_files


def test_websocket_handles_whisper_inference_failure_safely(tmp_path: Path) -> None:
    """Whisper inference errors during stop/streaming must return structured error and clean up."""
    app = _build_app(tmp_path)
    webm_bytes = _build_webm_opus_bytes(duration_seconds=0.6)
    before_files = _count_ws_temp_files()

    mock_model = MagicMock()
    mock_model.transcribe.side_effect = RuntimeError("CTranslate2 inference failure")

    with patch("app.services.whisper_service.WhisperModel", return_value=mock_model):
        with TestClient(app) as client:
            with client.websocket_connect("/api/transcriptions/ws") as ws:
                ws.send_json({"type": "start", "language": "en", "mime_type": "audio/webm"})
                assert ws.receive_json()["type"] == "ready"
                assert ws.receive_json()["type"] == "status"

                ws.send_bytes(webm_bytes)
                ws.send_json({"type": "stop"})

                msg = ws.receive_json()
                if msg["type"] == "status":
                    msg = ws.receive_json()
                assert msg["type"] == "error"
                assert msg["error_code"] == "transcription_failed"

    assert app.state.streaming_session_manager.active_session_count == 0
    assert _count_ws_temp_files() == before_files


def test_websocket_enforces_concurrent_session_limit(tmp_path: Path) -> None:
    """Connections exceeding ws_max_concurrent_sessions must be rejected with session_limit_reached."""
    app = _build_app(tmp_path, ws_max_concurrent_sessions=1)
    with TestClient(app) as client:
        with client.websocket_connect("/api/transcriptions/ws") as ws1:
            ws1.send_json({"type": "start", "language": "en", "mime_type": "audio/webm"})
            assert ws1.receive_json()["type"] == "ready"
            assert ws1.receive_json()["type"] == "status"
            assert app.state.streaming_session_manager.active_session_count == 1

            with client.websocket_connect("/api/transcriptions/ws") as ws2:
                err = ws2.receive_json()
                assert err["type"] == "error"
                assert err["error_code"] == "session_limit_reached"

            assert app.state.streaming_session_manager.active_session_count == 1

    assert app.state.streaming_session_manager.active_session_count == 0


def test_streaming_session_bounds_window_during_prolonged_silence() -> None:
    """Rolling window should advance past leading silence so buffer duration remains bounded."""
    settings = Settings(
        environment="test",
        ws_infer_interval_seconds=1.0,
        ws_rolling_window_seconds=4.0,
        ws_overlap_seconds=1.0,
    )
    session = StreamingTranscriptionSession(
        session_id="silence-window-test",
        language="en",
        mime_type="audio/webm",
        settings=settings,
    )
    try:
        webm_bytes = _build_webm_opus_bytes(duration_seconds=5.5)
        session.append_chunk(webm_bytes)

        mock_whisper = MagicMock()
        mock_whisper.transcribe_audio_array.return_value = MagicMock(
            transcription_text="",
            detected_language="en",
            language_probability=1.0,
            duration_seconds=5.5,
            processing_time_seconds=0.05,
            segments=(),
        )

        update, max_reached = session.process_incremental(mock_whisper)
        assert max_reached is False
        assert update is not None
        assert session._committed_sample_idx > 0
    finally:
        session.cleanup()


def test_websocket_rejects_wildcard_missing_empty_and_untrusted_in_production() -> None:
    """Production WebSockets must reject wildcard *, missing, empty, and untrusted Origins."""
    wildcard_prod = Settings.model_construct(
        environment="production",
        cors_origins=["*"],
    )
    assert _is_websocket_origin_allowed("https://any.example.com", wildcard_prod) is False
    assert _is_websocket_origin_allowed(None, wildcard_prod) is False
    assert _is_websocket_origin_allowed("", wildcard_prod) is False
    assert _is_websocket_origin_allowed("http://localhost:5173", wildcard_prod) is False

    app = create_app(
        Settings(
            environment="production",
            cors_origins=["https://speechflow.vercel.app"],
        )
    )

    with TestClient(app) as client:
        # Missing Origin header must be rejected in production
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/api/transcriptions/ws"):
                pass

        for disallowed_origin in (
            "https://evil.example.com",
            "http://localhost:5173",
            "http://[::1]:5173",
            "",
        ):
            with pytest.raises(WebSocketDisconnect):
                with client.websocket_connect(
                    "/api/transcriptions/ws",
                    headers={"Origin": disallowed_origin},
                ):
                    pass

        with client.websocket_connect(
            "/api/transcriptions/ws",
            headers={"Origin": "https://speechflow.vercel.app/"},
        ) as ws:
            ws.send_json({"type": "start", "language": "auto"})
            ready = ws.receive_json()
            assert ready["type"] == "ready"
            assert ready["language"] == "auto"


def test_websocket_preserves_local_development_origins() -> None:
    """Development mode should allow local Vite Origins, wildcard in dev, and non-browser clients."""
    dev_settings = Settings(environment="development")
    assert _is_websocket_origin_allowed("http://localhost:5173", dev_settings) is True
    assert _is_websocket_origin_allowed("http://127.0.0.1:5173", dev_settings) is True
    assert _is_websocket_origin_allowed(None, dev_settings) is True
    assert _is_websocket_origin_allowed("", dev_settings) is False
    assert _is_websocket_origin_allowed("https://evil.example.com", dev_settings) is False

    wildcard_dev = Settings(environment="development", cors_origins=["*"])
    assert _is_websocket_origin_allowed("http://localhost:5173", wildcard_dev) is True

    app = create_app(dev_settings)
    with TestClient(app) as client:
        for dev_origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
            with client.websocket_connect(
                "/api/transcriptions/ws",
                headers={"Origin": dev_origin},
            ) as ws:
                ws.send_json({"type": "start", "language": "en"})
                ready = ws.receive_json()
                assert ready["type"] == "ready"
                assert ready["language"] == "en"


def test_websocket_slot_recovers_after_limit_and_handles_json_audio_frames(
    tmp_path: Path,
) -> None:
    """Closing an active session must release the concurrency slot and accept base64 JSON chunks."""
    app = _build_app(tmp_path, ws_max_concurrent_sessions=1)
    webm_bytes = _build_webm_opus_bytes(duration_seconds=1.1)
    before_files = _count_ws_temp_files()

    mock_model = MagicMock()
    mock_model.transcribe.side_effect = lambda *_args, **_kwargs: (
        iter([MagicMock(start=0.0, end=1.0, text="Slot recovered successfully.")]),
        MagicMock(language="hi", language_probability=0.96, duration=1.1),
    )

    with patch("app.services.whisper_service.WhisperModel", return_value=mock_model):
        with TestClient(app) as client:
            with client.websocket_connect("/api/transcriptions/ws") as ws1:
                ws1.send_json({"type": "start", "language": "en", "mime_type": "audio/webm"})
                assert ws1.receive_json()["type"] == "ready"
                assert ws1.receive_json()["type"] == "status"

                with client.websocket_connect("/api/transcriptions/ws") as blocked_ws:
                    limit_err = blocked_ws.receive_json()
                    assert limit_err["type"] == "error"
                    assert limit_err["error_code"] == "session_limit_reached"

            # First session exited; concurrency slot should now accept a fresh connection.
            assert app.state.streaming_session_manager.active_session_count == 0
            with client.websocket_connect("/api/transcriptions/ws") as ws2:
                ws2.send_json({"type": "start", "language": "hi", "mime_type": "audio/webm"})
                ready = ws2.receive_json()
                assert ready["type"] == "ready"
                assert ready["language"] == "hi"
                assert ws2.receive_json()["type"] == "status"

                # Invalid base64 audio returns structured non-fatal error
                ws2.send_json({"type": "audio", "data": "not-valid-base64!!!"})
                bad_audio_err = ws2.receive_json()
                assert bad_audio_err["type"] == "error"
                assert bad_audio_err["error_code"] == "invalid_audio"

                # Valid base64 audio chunk succeeds through stop/finalization
                encoded = base64.b64encode(webm_bytes).decode("ascii")
                ws2.send_json({"type": "audio", "data": encoded})
                ws2.send_json({"type": "stop"})

                events = []
                while True:
                    event = ws2.receive_json()
                    events.append(event)
                    if event["type"] == "final_transcript":
                        break

                final_event = events[-1]
                assert final_event["text"] == "Slot recovered successfully."

    assert app.state.streaming_session_manager.active_session_count == 0
    assert _count_ws_temp_files() == before_files
