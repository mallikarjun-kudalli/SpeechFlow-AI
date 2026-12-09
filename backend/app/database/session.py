"""Database engine creation, session management, and lifecycle helpers."""

from collections.abc import Iterator
import logging

from fastapi import FastAPI, Request
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings

logger = logging.getLogger(__name__)


def create_db_engine(settings: Settings) -> Engine:
    """Create a configured SQLAlchemy Engine for MySQL or SQLite test URLs."""
    url = make_url(settings.resolved_database_url)

    if url.drivername.startswith("sqlite"):
        engine_kwargs: dict[str, object] = {
            "echo": settings.db_echo,
            "connect_args": {"check_same_thread": False},
        }
        if not url.database or url.database == ":memory:":
            engine_kwargs["poolclass"] = StaticPool
        return create_engine(settings.resolved_database_url, **engine_kwargs)

    return create_engine(
        settings.resolved_database_url,
        echo=settings.db_echo,
        pool_pre_ping=True,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_recycle=settings.db_pool_recycle,
        connect_args=settings.build_mysql_connect_args(include_timeout=True),
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a session factory bound to the given engine."""
    return sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )


def init_database(app: FastAPI, settings: Settings) -> None:
    """Initialize SQLAlchemy engine and session factory on application state."""
    engine = create_db_engine(settings)
    app.state.db_engine = engine
    app.state.session_factory = create_session_factory(engine)
    logger.info("Configured database engine for %s", settings.safe_database_target)


def check_database_connectivity(engine: Engine) -> bool:
    """Execute a lightweight connectivity check without raising on failure."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError as exc:
        logger.warning(
            "Database connectivity check failed (%s). Database endpoints will return 503 until available.",
            type(exc).__name__,
        )
        return False


def close_database(app: FastAPI) -> None:
    """Dispose the SQLAlchemy engine cleanly during shutdown."""
    engine: Engine | None = getattr(app.state, "db_engine", None)
    if engine is not None:
        engine.dispose()
        logger.info("Disposed database engine connection pool")


def get_db(request: Request) -> Iterator[Session]:
    """Yield a scoped SQLAlchemy session per request with clean rollback/close."""
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    db = session_factory()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
