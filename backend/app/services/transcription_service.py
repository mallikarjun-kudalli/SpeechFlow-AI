"""Service layer for transcription persistence, querying, and lifecycle operations."""

import logging

from sqlalchemy import func, or_, select
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    DatabaseConnectionError,
    DatabaseOperationError,
    NotFoundError,
)
from app.models.transcription import Transcription
from app.schemas.transcription import TranscriptionCreate, TranscriptionUpdate

logger = logging.getLogger(__name__)


def _escape_like_pattern(value: str) -> str:
    """Escape SQL LIKE wildcards so literal user search terms match accurately."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _handle_db_exception(db: Session, action: str, exc: SQLAlchemyError) -> None:
    """Roll back failed transactions and map SQLAlchemy errors to safe API exceptions."""
    db.rollback()
    if isinstance(exc, (OperationalError, InterfaceError)):
        logger.error("Database connection failure during %s (%s)", action, type(exc).__name__)
        raise DatabaseConnectionError() from exc
    logger.error("Database operation failure during %s (%s)", action, type(exc).__name__)
    raise DatabaseOperationError() from exc


def create_transcription(db: Session, payload: TranscriptionCreate) -> Transcription:
    """Persist a new transcription record."""
    record = Transcription(
        title=payload.title,
        transcription_text=payload.transcription_text,
        language=payload.language,
        duration_seconds=payload.duration_seconds,
    )
    try:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    except SQLAlchemyError as exc:
        _handle_db_exception(db, "create_transcription", exc)
        raise  # pragma: no cover


def list_transcriptions(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    language: str | None = None,
) -> tuple[list[Transcription], int]:
    """Return paginated transcriptions ordered from most recent to oldest."""
    filters = []

    if language is not None and language.strip():
        normalized_language = language.strip().lower()
        filters.append(Transcription.language == normalized_language)

    if search is not None and search.strip():
        escaped = _escape_like_pattern(search.strip())
        pattern = f"%{escaped}%"
        filters.append(
            or_(
                Transcription.title.ilike(pattern, escape="\\"),
                Transcription.transcription_text.ilike(pattern, escape="\\"),
            )
        )

    count_stmt = select(func.count()).select_from(Transcription)
    items_stmt = select(Transcription)

    if filters:
        count_stmt = count_stmt.where(*filters)
        items_stmt = items_stmt.where(*filters)

    items_stmt = (
        items_stmt.order_by(Transcription.created_at.desc(), Transcription.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    try:
        total = int(db.scalar(count_stmt) or 0)
        items = list(db.scalars(items_stmt).all())
        return items, total
    except SQLAlchemyError as exc:
        _handle_db_exception(db, "list_transcriptions", exc)
        raise  # pragma: no cover


def get_transcription_by_id(db: Session, transcription_id: str) -> Transcription:
    """Fetch a single transcription by ID or raise NotFoundError."""
    try:
        record = db.get(Transcription, transcription_id)
    except SQLAlchemyError as exc:
        _handle_db_exception(db, "get_transcription_by_id", exc)
        raise  # pragma: no cover

    if record is None:
        raise NotFoundError(f"Transcription '{transcription_id}' was not found.")
    return record


def update_transcription(
    db: Session,
    transcription_id: str,
    payload: TranscriptionUpdate,
) -> Transcription:
    """Update a transcription's title and text (and optional metadata)."""
    record = get_transcription_by_id(db, transcription_id)
    record.title = payload.title
    record.transcription_text = payload.transcription_text
    if payload.language is not None:
        record.language = payload.language
    if payload.duration_seconds is not None:
        record.duration_seconds = payload.duration_seconds

    try:
        db.commit()
        db.refresh(record)
        return record
    except SQLAlchemyError as exc:
        _handle_db_exception(db, "update_transcription", exc)
        raise  # pragma: no cover


def delete_transcription(db: Session, transcription_id: str) -> None:
    """Delete an existing transcription by ID or raise NotFoundError."""
    record = get_transcription_by_id(db, transcription_id)
    try:
        db.delete(record)
        db.commit()
    except SQLAlchemyError as exc:
        _handle_db_exception(db, "delete_transcription", exc)
