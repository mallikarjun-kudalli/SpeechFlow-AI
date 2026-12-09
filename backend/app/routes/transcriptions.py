"""REST and WebSocket endpoints for speech transcription and CRUD history management."""

import base64
import binascii
import json
import logging
import math
from typing import Annotated
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings, is_localhost_origin
from app.core.exceptions import AppError
from app.database import get_db
from app.schemas.transcription import (
    TranscriptionCreate,
    TranscriptionInferenceResponse,
    TranscriptionListResponse,
    TranscriptionResponse,
    TranscriptionUpdate,
    validate_language_code,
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
from app.services import audio_service, transcription_service
from app.services.streaming_service import (
    StreamingSessionManager,
    StreamingTranscriptionSession,
)
from app.services.whisper_service import WhisperService, get_whisper_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/transcriptions", tags=["Transcriptions"])


async def _safe_send_event(websocket: WebSocket, event: BaseModel) -> bool:
    """Send a Pydantic WebSocket event if the connection is still open."""
    try:
        await websocket.send_text(event.model_dump_json())
        return True
    except (WebSocketDisconnect, RuntimeError):
        return False


async def _safe_close_ws(websocket: WebSocket, code: int = 1000) -> None:
    """Close a WebSocket connection gracefully, ignoring already-closed state."""
    try:
        await websocket.close(code=code)
    except (WebSocketDisconnect, RuntimeError):
        pass


def _is_websocket_origin_allowed(origin: str | None, settings: Settings) -> bool:
    """Validate browser WebSocket Origin headers against configured CORS origins."""
    allowed_origins = [
        item.strip().rstrip("/").lower()
        for item in settings.cors_origins
        if item.strip()
    ]

    if settings.environment == "production":
        if "*" in allowed_origins:
            return False
        if origin is None:
            return False
        normalized_origin = origin.strip().rstrip("/").lower()
        if not normalized_origin or is_localhost_origin(normalized_origin):
            return False
        return normalized_origin in allowed_origins

    if "*" in allowed_origins:
        return True
    if origin is None:
        return True

    normalized_origin = origin.strip().rstrip("/").lower()
    if not normalized_origin:
        return False
    return normalized_origin in allowed_origins


@router.websocket("/ws")
async def transcribe_websocket_endpoint(websocket: WebSocket) -> None:
    """Near-real-time microphone transcription over WebSocket using rolling Whisper windows."""
    settings: Settings = websocket.app.state.settings
    origin = websocket.headers.get("origin")
    if not _is_websocket_origin_allowed(origin, settings):
        logger.warning(
            "Rejected WebSocket connection from disallowed origin %r (env=%s)",
            origin,
            settings.environment,
        )
        await websocket.close(code=1008)
        return

    whisper_service: WhisperService = websocket.app.state.whisper_service
    session_manager: StreamingSessionManager = websocket.app.state.streaming_session_manager

    session_id = str(uuid.uuid4())
    await websocket.accept()

    if not session_manager.acquire_session(session_id):
        await _safe_send_event(
            websocket,
            WsErrorEvent(
                session_id=session_id,
                error_code="session_limit_reached",
                detail=(
                    "Maximum concurrent recording sessions reached. "
                    "Please wait for an active session to finish."
                ),
            ),
        )
        await _safe_close_ws(websocket, code=1013)
        return

    session: StreamingTranscriptionSession | None = None
    acquired = True

    try:
        # Phase 1: Wait for a valid 'start' control message.
        while session is None:
            raw_message = await websocket.receive()
            if raw_message.get("type") == "websocket.disconnect":
                return

            if raw_message.get("bytes") is not None:
                await _safe_send_event(
                    websocket,
                    WsErrorEvent(
                        session_id=session_id,
                        error_code="session_not_started",
                        detail="Send a JSON 'start' control message before streaming audio.",
                    ),
                )
                await _safe_close_ws(websocket, code=1008)
                return

            text_frame = raw_message.get("text")
            if text_frame is None:
                continue

            try:
                payload = json.loads(text_frame)
                start_msg = WsStartMessage.model_validate(payload)
                resolved_mime = start_msg.mime_type or "audio/webm"
                session = StreamingTranscriptionSession(
                    session_id=session_id,
                    language=start_msg.language,
                    mime_type=resolved_mime,
                    settings=settings,
                )
            except (json.JSONDecodeError, ValidationError, AppError) as exc:
                detail = (
                    exc.detail
                    if isinstance(exc, AppError)
                    else "Invalid session initialization message. Expected JSON {'type': 'start', 'language': 'auto'}."
                )
                error_code = exc.error_code if isinstance(exc, AppError) else "invalid_start_message"
                await _safe_send_event(
                    websocket,
                    WsErrorEvent(
                        session_id=session_id,
                        error_code=error_code,
                        detail=detail,
                    ),
                )
                await _safe_close_ws(websocket, code=1008)
                return

        logger.info(
            "Started WebSocket transcription session %s (language=%s, mime_type=%s)",
            session_id,
            session.language,
            session.mime_type,
        )
        await _safe_send_event(
            websocket,
            WsReadyEvent(
                session_id=session_id,
                language=session.language,
                mime_type=session.mime_type,
                chunk_interval_ms=settings.ws_chunk_interval_ms,
                max_duration_seconds=settings.ws_max_session_duration_seconds,
            ),
        )
        await _safe_send_event(
            websocket,
            WsStatusEvent(
                session_id=session_id,
                status="recording",
                message="Recording active. Streaming audio chunks.",
            ),
        )

        # Phase 2: Receive binary/JSON audio chunks and 'stop' control message.
        while True:
            raw_message = await websocket.receive()
            if raw_message.get("type") == "websocket.disconnect":
                return

            chunk_bytes: bytes | None = raw_message.get("bytes")
            if chunk_bytes is None and raw_message.get("text") is not None:
                try:
                    data = json.loads(raw_message["text"])
                    if not isinstance(data, dict):
                        raise ValueError("Control payload must be a JSON object.")
                except (json.JSONDecodeError, ValueError):
                    await _safe_send_event(
                        websocket,
                        WsErrorEvent(
                            session_id=session_id,
                            error_code="invalid_message",
                            detail="Malformed JSON control message.",
                        ),
                    )
                    continue

                msg_type = data.get("type")
                if msg_type == "stop":
                    try:
                        WsStopMessage.model_validate(data)
                    except ValidationError:
                        await _safe_send_event(
                            websocket,
                            WsErrorEvent(
                                session_id=session_id,
                                error_code="invalid_message",
                                detail="Invalid stop message payload.",
                            ),
                        )
                        continue

                    await _safe_send_event(
                        websocket,
                        WsStatusEvent(
                            session_id=session_id,
                            status="processing",
                            message="Finalizing transcription...",
                        ),
                    )
                    try:
                        final_result = await run_in_threadpool(
                            session.finalize, whisper_service
                        )
                    except AppError as exc:
                        await _safe_send_event(
                            websocket,
                            WsErrorEvent(
                                session_id=session_id,
                                error_code=exc.error_code,
                                detail=exc.detail,
                            ),
                        )
                        await _safe_close_ws(websocket, code=1011)
                        return

                    await _safe_send_event(
                        websocket,
                        WsFinalTranscriptEvent(
                            session_id=session_id,
                            text=final_result.text,
                            detected_language=final_result.detected_language,
                            language_probability=final_result.language_probability,
                            duration_seconds=final_result.duration_seconds,
                            processing_time_seconds=final_result.processing_time_seconds,
                        ),
                    )
                    await _safe_send_event(
                        websocket,
                        WsStatusEvent(
                            session_id=session_id,
                            status="completed",
                            message="Transcription complete.",
                        ),
                    )
                    await _safe_close_ws(websocket, code=1000)
                    return

                if msg_type == "audio":
                    try:
                        audio_msg = WsAudioJsonMessage.model_validate(data)
                        chunk_bytes = base64.b64decode(audio_msg.data, validate=True)
                    except (ValidationError, binascii.Error, ValueError):
                        await _safe_send_event(
                            websocket,
                            WsErrorEvent(
                                session_id=session_id,
                                error_code="invalid_audio",
                                detail="Invalid base64 audio payload.",
                            ),
                        )
                        continue
                else:
                    await _safe_send_event(
                        websocket,
                        WsErrorEvent(
                            session_id=session_id,
                            error_code="invalid_message",
                            detail="Unsupported WebSocket message type.",
                        ),
                    )
                    continue

            if chunk_bytes is None:
                continue

            if len(chunk_bytes) == 0:
                await _safe_send_event(
                    websocket,
                    WsErrorEvent(
                        session_id=session_id,
                        error_code="invalid_audio",
                        detail="Empty audio chunk received.",
                    ),
                )
                continue

            try:
                session.append_chunk(chunk_bytes)
                if session.elapsed_wall_seconds >= settings.ws_max_session_duration_seconds:
                    await _safe_send_event(
                        websocket,
                        WsStatusEvent(
                            session_id=session_id,
                            status="stopping",
                            message="Maximum recording duration reached. Finalizing transcript...",
                        ),
                    )
                    final_result = await run_in_threadpool(
                        session.finalize, whisper_service
                    )
                    await _safe_send_event(
                        websocket,
                        WsFinalTranscriptEvent(
                            session_id=session_id,
                            text=final_result.text,
                            detected_language=final_result.detected_language,
                            language_probability=final_result.language_probability,
                            duration_seconds=final_result.duration_seconds,
                            processing_time_seconds=final_result.processing_time_seconds,
                        ),
                    )
                    await _safe_close_ws(websocket, code=1000)
                    return

                partial_update, max_duration_reached = await run_in_threadpool(
                    session.process_incremental, whisper_service
                )
            except AppError as exc:
                await _safe_send_event(
                    websocket,
                    WsErrorEvent(
                        session_id=session_id,
                        error_code=exc.error_code,
                        detail=exc.detail,
                    ),
                )
                close_code = 1009 if exc.status_code == 413 else 1008
                await _safe_close_ws(websocket, code=close_code)
                return

            if partial_update is not None:
                await _safe_send_event(
                    websocket,
                    WsPartialTranscriptEvent(
                        session_id=session_id,
                        text=partial_update.text,
                        committed_text=partial_update.committed_text,
                        partial_text=partial_update.partial_text,
                        detected_language=partial_update.detected_language,
                        language_probability=partial_update.language_probability,
                        duration_seconds=partial_update.duration_seconds,
                        processing_time_seconds=partial_update.processing_time_seconds,
                    ),
                )

            if max_duration_reached:
                await _safe_send_event(
                    websocket,
                    WsStatusEvent(
                        session_id=session_id,
                        status="stopping",
                        message="Maximum recording duration reached. Finalizing transcript...",
                    ),
                )
                final_result = await run_in_threadpool(
                    session.finalize, whisper_service
                )
                await _safe_send_event(
                    websocket,
                    WsFinalTranscriptEvent(
                        session_id=session_id,
                        text=final_result.text,
                        detected_language=final_result.detected_language,
                        language_probability=final_result.language_probability,
                        duration_seconds=final_result.duration_seconds,
                        processing_time_seconds=final_result.processing_time_seconds,
                    ),
                )
                await _safe_close_ws(websocket, code=1000)
                return
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected from session %s", session_id)
    except Exception as exc:
        logger.exception(
            "Unexpected error in WebSocket session %s (%s)",
            session_id,
            type(exc).__name__,
        )
        await _safe_send_event(
            websocket,
            WsErrorEvent(
                session_id=session_id,
                error_code="websocket_error",
                detail="An unexpected streaming error occurred.",
            ),
        )
        await _safe_close_ws(websocket, code=1011)
    finally:
        if session is not None:
            session.cleanup()
        if acquired:
            session_manager.release_session(session_id)
        logger.info("Cleaned up WebSocket session %s", session_id)


@router.post(
    "/transcribe",
    response_model=TranscriptionInferenceResponse,
    status_code=status.HTTP_200_OK,
    summary="Transcribe an uploaded audio file",
    description=(
        "Run open-source faster-whisper speech recognition on an uploaded audio file "
        "without persisting the result to the database."
    ),
)
async def transcribe_audio_endpoint(
    settings: Annotated[Settings, Depends(get_settings)],
    whisper_service: Annotated[WhisperService, Depends(get_whisper_service)],
    file: Annotated[UploadFile, File(description="Audio file (WAV, MP3, M4A, WebM, OGG, FLAC)")],
    language: Annotated[
        str,
        Form(description="Language code ('auto', 'en', 'hi', 'kn', or ISO code)"),
    ] = "auto",
) -> TranscriptionInferenceResponse:
    """Validate an uploaded audio file and run faster-whisper inference off the event loop."""
    try:
        validated_language = validate_language_code(language)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    temp_path = await audio_service.save_upload_to_temp_file(
        file,
        max_size_bytes=settings.max_audio_file_size_bytes,
    )
    try:
        duration_hint = await run_in_threadpool(
            audio_service.inspect_and_validate_audio,
            temp_path,
        )
        result = await run_in_threadpool(
            whisper_service.transcribe_file,
            temp_path,
            validated_language,
            duration_hint,
        )
        return TranscriptionInferenceResponse(
            transcription_text=result.transcription_text,
            detected_language=result.detected_language,
            language_probability=result.language_probability,
            duration_seconds=result.duration_seconds,
            processing_time_seconds=result.processing_time_seconds,
        )
    finally:
        await file.close()
        audio_service.cleanup_temp_file(temp_path)


@router.post(
    "",
    response_model=TranscriptionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a transcription",
    description="Validate and persist a new speech transcription record.",
)
async def create_transcription_endpoint(
    payload: TranscriptionCreate,
    db: Annotated[Session, Depends(get_db)],
) -> TranscriptionResponse:
    """Create and persist a transcription."""
    record = transcription_service.create_transcription(db, payload)
    return TranscriptionResponse.model_validate(record)


@router.get(
    "",
    response_model=TranscriptionListResponse,
    status_code=status.HTTP_200_OK,
    summary="List transcription history",
    description="Retrieve paginated transcriptions ordered from most recent to oldest.",
)
async def list_transcriptions_endpoint(
    db: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1, description="1-based page index")] = 1,
    page_size: Annotated[
        int, Query(ge=1, le=100, description="Number of records per page")
    ] = 20,
    search: Annotated[
        str | None,
        Query(max_length=200, description="Case-insensitive search across title and text"),
    ] = None,
    language: Annotated[
        str | None,
        Query(max_length=32, description="Filter records by language code"),
    ] = None,
) -> TranscriptionListResponse:
    """List saved transcriptions with optional search, language filter, and pagination."""
    items, total = transcription_service.list_transcriptions(
        db,
        page=page,
        page_size=page_size,
        search=search,
        language=language,
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return TranscriptionListResponse(
        items=[TranscriptionResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/{transcription_id}",
    response_model=TranscriptionResponse,
    status_code=status.HTTP_200_OK,
    summary="Get transcription by ID",
    description="Retrieve a single transcription record by its UUID.",
)
async def get_transcription_endpoint(
    transcription_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> TranscriptionResponse:
    """Retrieve a single transcription record."""
    record = transcription_service.get_transcription_by_id(db, transcription_id)
    return TranscriptionResponse.model_validate(record)


@router.put(
    "/{transcription_id}",
    response_model=TranscriptionResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a transcription",
    description="Update the title and transcription text of an existing record.",
)
async def update_transcription_endpoint(
    transcription_id: str,
    payload: TranscriptionUpdate,
    db: Annotated[Session, Depends(get_db)],
) -> TranscriptionResponse:
    """Update an existing transcription record."""
    record = transcription_service.update_transcription(db, transcription_id, payload)
    return TranscriptionResponse.model_validate(record)


@router.delete(
    "/{transcription_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a transcription",
    description="Delete an existing transcription record by its UUID.",
)
async def delete_transcription_endpoint(
    transcription_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Delete a transcription record."""
    transcription_service.delete_transcription(db, transcription_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
