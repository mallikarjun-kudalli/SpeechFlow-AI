"""Automated tests for transcription persistence, CRUD API endpoints, and migrations."""

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.database import get_db
from app.main import create_app
from app.models.transcription import Transcription

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _run_alembic_upgrade(db_path: Path) -> None:
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.cmd_opts = type("Args", (), {"x": [f"db_url=sqlite:///{db_path.as_posix()}"]})()
    command.upgrade(alembic_cfg, "head")


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    """Provide a FastAPI TestClient backed by an isolated migrated SQLite database."""
    db_file = tmp_path / "test_speechflow.db"
    _run_alembic_upgrade(db_file)

    settings = Settings(
        environment="test",
        database_url=f"sqlite:///{db_file.as_posix()}",
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def test_create_transcription_returns_201_and_persists(client: TestClient) -> None:
    """POST /api/transcriptions should validate, persist, and return the created record."""
    response = client.post(
        "/api/transcriptions",
        json={
            "title": "  Product Architecture Sync  ",
            "transcription_text": "  Discussed multilingual Whisper streaming pipeline. ",
            "language": "EN",
            "duration_seconds": 42.5,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert len(body["id"]) == 36
    assert body["title"] == "Product Architecture Sync"
    assert body["transcription_text"] == "Discussed multilingual Whisper streaming pipeline."
    assert body["language"] == "en"
    assert body["duration_seconds"] == 42.5
    assert "created_at" in body
    assert "updated_at" in body


def test_get_transcription_by_id_returns_record(client: TestClient) -> None:
    """GET /api/transcriptions/{id} should return the persisted transcription."""
    created = client.post(
        "/api/transcriptions",
        json={
            "title": "Customer Call",
            "transcription_text": "Hello, welcome to SpeechFlow AI.",
            "language": "en",
            "duration_seconds": 15.0,
        },
    ).json()

    response = client.get(f"/api/transcriptions/{created['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]
    assert response.json()["title"] == "Customer Call"


def test_update_transcription_updates_fields(client: TestClient) -> None:
    """PUT /api/transcriptions/{id} should update title and transcription text."""
    created = client.post(
        "/api/transcriptions",
        json={
            "title": "Draft Note",
            "transcription_text": "Initial transcript text.",
            "language": "auto",
            "duration_seconds": 10.0,
        },
    ).json()

    response = client.put(
        f"/api/transcriptions/{created['id']}",
        json={
            "title": "Finalized Note",
            "transcription_text": "Updated and reviewed transcript content.",
        },
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == created["id"]
    assert updated["title"] == "Finalized Note"
    assert updated["transcription_text"] == "Updated and reviewed transcript content."
    assert updated["language"] == "auto"
    assert updated["duration_seconds"] == 10.0


def test_delete_transcription_removes_record(client: TestClient) -> None:
    """DELETE /api/transcriptions/{id} should delete the record and return 204."""
    created = client.post(
        "/api/transcriptions",
        json={
            "title": "Temporary Memo",
            "transcription_text": "Delete this memo after testing.",
            "language": "en",
            "duration_seconds": 4.0,
        },
    ).json()

    delete_response = client.delete(f"/api/transcriptions/{created['id']}")
    assert delete_response.status_code == 204
    assert delete_response.content == b""

    get_response = client.get(f"/api/transcriptions/{created['id']}")
    assert get_response.status_code == 404
    assert get_response.json()["error_code"] == "not_found"


def test_missing_record_returns_404_across_endpoints(client: TestClient) -> None:
    """GET, PUT, and DELETE for unknown IDs should return structured 404 errors."""
    missing_id = "00000000-0000-0000-0000-000000000000"

    get_resp = client.get(f"/api/transcriptions/{missing_id}")
    assert get_resp.status_code == 404
    assert get_resp.json()["error_code"] == "not_found"

    put_resp = client.put(
        f"/api/transcriptions/{missing_id}",
        json={"title": "Title", "transcription_text": "Meaningful text"},
    )
    assert put_resp.status_code == 404
    assert put_resp.json()["error_code"] == "not_found"

    del_resp = client.delete(f"/api/transcriptions/{missing_id}")
    assert del_resp.status_code == 404
    assert del_resp.json()["error_code"] == "not_found"


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "", "transcription_text": "Valid text"},
        {"title": "   ", "transcription_text": "Valid text"},
        {"title": "Valid title", "transcription_text": ""},
        {"title": "Valid title", "transcription_text": "   \n\t  "},
        {"title": "Valid title", "transcription_text": "Valid text", "duration_seconds": -1.5},
        {"title": "Valid title", "transcription_text": "Valid text", "language": "12345"},
    ],
)
def test_create_transcription_validation_errors_return_422(
    client: TestClient, payload: dict[str, object]
) -> None:
    """Invalid creation payloads must fail validation with HTTP 422."""
    response = client.post("/api/transcriptions", json=payload)
    assert response.status_code == 422
    assert response.json()["error_code"] == "validation_error"


def test_update_transcription_validation_errors_return_422(client: TestClient) -> None:
    """PUT /api/transcriptions/{id} must reject blank title or transcription text."""
    created = client.post(
        "/api/transcriptions",
        json={
            "title": "Valid Title",
            "transcription_text": "Original content.",
            "language": "en",
        },
    ).json()

    response = client.put(
        f"/api/transcriptions/{created['id']}",
        json={"title": "   ", "transcription_text": "Updated content."},
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "validation_error"


def test_list_transcriptions_orders_most_recent_first_with_pagination_and_filters(
    tmp_path: Path,
) -> None:
    """GET /api/transcriptions should support ordering, pagination, search, and language filtering."""
    db_file = tmp_path / "list_test.db"
    _run_alembic_upgrade(db_file)
    app = create_app(
        Settings(
            environment="test",
            database_url=f"sqlite:///{db_file.as_posix()}",
        )
    )

    base_time = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
    records = [
        Transcription(
            id="11111111-1111-1111-1111-111111111111",
            title="Morning Standup",
            transcription_text="Reviewed sprint priorities with 100% completion.",
            language="en",
            duration_seconds=120.0,
            created_at=base_time,
            updated_at=base_time,
        ),
        Transcription(
            id="22222222-2222-2222-2222-222222222222",
            title="Hindi Voice Memo",
            transcription_text="Project timeline discussion in Hindi.",
            language="hi",
            duration_seconds=65.0,
            created_at=base_time + timedelta(minutes=5),
            updated_at=base_time + timedelta(minutes=5),
        ),
        Transcription(
            id="33333333-3333-3333-3333-333333333333",
            title="Kannada Session",
            transcription_text="Reviewed quarterly timeline milestones.",
            language="kn",
            duration_seconds=90.0,
            created_at=base_time + timedelta(minutes=10),
            updated_at=base_time + timedelta(minutes=10),
        ),
        Transcription(
            id="44444444-4444-4444-4444-444444444444",
            title="Design Review",
            transcription_text="Finalized architecture notes.",
            language="en",
            duration_seconds=180.0,
            created_at=base_time + timedelta(minutes=15),
            updated_at=base_time + timedelta(minutes=15),
        ),
    ]

    with app.state.session_factory() as db:
        db.add_all(records)
        db.commit()

    with TestClient(app) as client:
        # Ordering & pagination
        page_1 = client.get("/api/transcriptions?page=1&page_size=2").json()
        assert page_1["total"] == 4
        assert page_1["total_pages"] == 2
        assert page_1["page"] == 1
        assert [item["title"] for item in page_1["items"]] == [
            "Design Review",
            "Kannada Session",
        ]

        page_2 = client.get("/api/transcriptions?page=2&page_size=2").json()
        assert [item["title"] for item in page_2["items"]] == [
            "Hindi Voice Memo",
            "Morning Standup",
        ]

        # Language filter
        en_only = client.get("/api/transcriptions?language=EN").json()
        assert en_only["total"] == 2
        assert [item["title"] for item in en_only["items"]] == [
            "Design Review",
            "Morning Standup",
        ]

        # Search across title and transcription_text
        timeline_hits = client.get("/api/transcriptions?search=timeline").json()
        assert timeline_hits["total"] == 2
        assert [item["title"] for item in timeline_hits["items"]] == [
            "Kannada Session",
            "Hindi Voice Memo",
        ]

        # Literal percent wildcard escaping
        percent_hits = client.get("/api/transcriptions?search=100%25").json()
        assert percent_hits["total"] == 1
        assert percent_hits["items"][0]["title"] == "Morning Standup"

        # Combined language + search
        combined = client.get("/api/transcriptions?language=kn&search=timeline").json()
        assert combined["total"] == 1
        assert combined["items"][0]["title"] == "Kannada Session"


def test_database_connection_error_returns_sanitized_503() -> None:
    """Database connection failures should return 503 without leaking credentials."""
    app = create_app(
        Settings(
            environment="test",
            database_url="mysql+pymysql://secret_user:super_secret_pw@127.0.0.1:3306/db",
        )
    )

    failing_session = MagicMock()
    failing_session.scalar.side_effect = OperationalError(
        "SELECT 1",
        None,
        Exception("Access denied for user 'secret_user' using password 'super_secret_pw'"),
    )

    def _override_db() -> Iterator[MagicMock]:
        yield failing_session

    app.dependency_overrides[get_db] = _override_db

    with TestClient(app) as client:
        response = client.get("/api/transcriptions")

    assert response.status_code == 503
    body = response.json()
    assert body["error_code"] == "database_unavailable"
    assert "super_secret_pw" not in response.text
    assert "secret_user" not in response.text
    assert "Access denied" not in response.text


def test_alembic_migrations_are_idempotent_and_reversible(tmp_path: Path) -> None:
    """Alembic upgrade/downgrade should run cleanly without destroying existing data on re-run."""
    db_file = tmp_path / "alembic_test.db"
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.cmd_opts = type("Args", (), {"x": [f"db_url=sqlite:///{db_file.as_posix()}"]})()

    command.upgrade(alembic_cfg, "head")
    # Running upgrade again must not drop or recreate existing records
    app = create_app(
        Settings(
            environment="test",
            database_url=f"sqlite:///{db_file.as_posix()}",
        )
    )
    with TestClient(app) as client:
        created = client.post(
            "/api/transcriptions",
            json={"title": "Keep Me", "transcription_text": "Preserved across migration."},
        )
        assert created.status_code == 201

    command.upgrade(alembic_cfg, "head")
    with TestClient(app) as client:
        listed = client.get("/api/transcriptions").json()
        assert listed["total"] == 1
        assert listed["items"][0]["title"] == "Keep Me"

    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")


def test_unicode_transcriptions_persist_and_search_correctly(client: TestClient) -> None:
    """Hindi, Kannada, and mixed-language Unicode text must persist and filter cleanly."""
    payloads = [
        {
            "title": "हिंदी वॉयस नोट",
            "transcription_text": "नमस्ते, यह SpeechFlow AI बहुभाषी परीक्षण है।",
            "language": "hi",
            "duration_seconds": 8.4,
        },
        {
            "title": "ಕನ್ನಡ ಸಭೆಯ ಟಿಪ್ಪಣಿ",
            "transcription_text": "ನಮಸ್ಕಾರ, ಇದು SpeechFlow AI ಪರೀಕ್ಷೆಯಾಗಿದೆ ಮತ್ತು latency ಪರಿಶೀಲನೆ.",
            "language": "kn",
            "duration_seconds": 11.2,
        },
        {
            "title": "Mixed Hinglish Sync",
            "transcription_text": "Meeting में target latency 200ms से कम रखनी है.",
            "language": "hi",
            "duration_seconds": 6.0,
        },
    ]

    created_records = []
    for payload in payloads:
        resp = client.post("/api/transcriptions", json=payload)
        assert resp.status_code == 201
        created_records.append(resp.json())

    # Exact UTF-8 / Unicode round-trip on GET by ID
    kn_fetched = client.get(f"/api/transcriptions/{created_records[1]['id']}")
    assert kn_fetched.status_code == 200
    assert kn_fetched.json()["title"] == payloads[1]["title"]
    assert kn_fetched.json()["transcription_text"] == payloads[1]["transcription_text"]

    # Search in Hindi script inside transcription_text
    hi_search = client.get("/api/transcriptions", params={"search": "परीक्षण"})
    assert hi_search.status_code == 200
    assert hi_search.json()["total"] == 1
    assert hi_search.json()["items"][0]["title"] == payloads[0]["title"]

    # Search in Kannada script inside title + filter by language=kn
    kn_search = client.get("/api/transcriptions", params={"search": "ಕನ್ನಡ", "language": "kn"})
    assert kn_search.status_code == 200
    assert kn_search.json()["total"] == 1
    assert kn_search.json()["items"][0]["id"] == created_records[1]["id"]

    # Search in code-switched Hindi record
    mixed_search = client.get("/api/transcriptions", params={"search": "latency", "language": "hi"})
    assert mixed_search.status_code == 200
    assert mixed_search.json()["total"] == 1
    assert mixed_search.json()["items"][0]["id"] == created_records[2]["id"]


def test_update_transcription_preserves_created_at_and_rejects_blank_text(
    tmp_path: Path,
) -> None:
    """Editing title or text must preserve created_at and reject blank transcription text."""
    db_file = tmp_path / "update_preserve_created.db"
    _run_alembic_upgrade(db_file)
    app = create_app(
        Settings(
            environment="test",
            database_url=f"sqlite:///{db_file.as_posix()}",
        )
    )

    original_created_at = datetime(2026, 12, 1, 9, 30, 0, tzinfo=timezone.utc)
    record_id = "55555555-5555-5555-5555-555555555555"
    with app.state.session_factory() as db:
        db.add(
            Transcription(
                id=record_id,
                title="Initial Title",
                transcription_text="Initial transcript sentence.",
                language="en",
                duration_seconds=14.0,
                created_at=original_created_at,
                updated_at=original_created_at,
            )
        )
        db.commit()

    with TestClient(app) as client:
        update_resp = client.put(
            f"/api/transcriptions/{record_id}",
            json={
                "title": "Edited Title",
                "transcription_text": "Edited transcript sentence with clarifications.",
            },
        )
        assert update_resp.status_code == 200
        body = update_resp.json()
        assert body["title"] == "Edited Title"
        assert body["transcription_text"] == "Edited transcript sentence with clarifications."
        assert datetime.fromisoformat(body["created_at"]) == original_created_at
        assert datetime.fromisoformat(body["updated_at"]) >= original_created_at

        blank_text_resp = client.put(
            f"/api/transcriptions/{record_id}",
            json={"title": "Valid Title", "transcription_text": "   \n\t "},
        )
        assert blank_text_resp.status_code == 422
        assert blank_text_resp.json()["error_code"] == "validation_error"


def test_save_completed_transcript_surfaces_first_in_history(client: TestClient) -> None:
    """Saving a finished transcription payload must persist it at the top of history."""
    older = client.post(
        "/api/transcriptions",
        json={
            "title": "Earlier Call",
            "transcription_text": "Earlier saved transcript.",
            "language": "en",
            "duration_seconds": 12.0,
        },
    )
    assert older.status_code == 201

    newest = client.post(
        "/api/transcriptions",
        json={
            "title": "Live Voice Recording",
            "transcription_text": "Actual recognized speech from microphone session.",
            "language": "en",
            "duration_seconds": 9.37,
        },
    )
    assert newest.status_code == 201
    newest_id = newest.json()["id"]

    history = client.get("/api/transcriptions", params={"page": 1, "page_size": 10})
    assert history.status_code == 200
    items = history.json()["items"]
    assert history.json()["total"] == 2
    assert items[0]["id"] == newest_id
    assert items[0]["duration_seconds"] == 9.37


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        (
            "POST",
            "/api/transcriptions",
            {
                "title": "Title",
                "transcription_text": "Valid speech text.",
                "language": "en",
                "duration_seconds": 3.0,
            },
        ),
        (
            "PUT",
            "/api/transcriptions/00000000-0000-0000-0000-000000000000",
            {"title": "Title", "transcription_text": "Updated speech text."},
        ),
        (
            "DELETE",
            "/api/transcriptions/00000000-0000-0000-0000-000000000000",
            None,
        ),
    ],
)
def test_database_unavailable_write_endpoints_return_sanitized_503(
    method: str,
    path: str,
    payload: dict[str, object] | None,
) -> None:
    """Write endpoints must also return sanitized 503 responses when database fails."""
    app = create_app(
        Settings(
            environment="test",
            database_url="mysql+pymysql://dbuser:top_secret_pw@127.0.0.1:3306/speechflow_ai",
        )
    )

    failing_session = MagicMock()
    failing_session.commit.side_effect = OperationalError(
        "COMMIT",
        None,
        Exception("Can't connect using password top_secret_pw for dbuser"),
    )
    failing_session.get.side_effect = OperationalError(
        "SELECT",
        None,
        Exception("Can't connect using password top_secret_pw for dbuser"),
    )

    def _override_db() -> Iterator[MagicMock]:
        yield failing_session

    app.dependency_overrides[get_db] = _override_db

    with TestClient(app) as client:
        response = client.request(method, path, json=payload)

    assert response.status_code == 503
    assert response.json()["error_code"] == "database_unavailable"
    assert "top_secret_pw" not in response.text
    assert "dbuser" not in response.text


def test_history_pagination_bounds_case_insensitive_search_and_404_edges(
    client: TestClient,
) -> None:
    """History queries should normalize search case and return 404/422 cleanly on edge inputs."""
    created_resp = client.post(
        "/api/transcriptions",
        json={
            "title": "Weekly Multilingual Sync",
            "transcription_text": "Reviewed Hindi and English recognition accuracy.",
            "language": "EN",
            "duration_seconds": 18.5,
        },
    )
    assert created_resp.status_code == 201
    created_id = created_resp.json()["id"]
    assert created_resp.json()["language"] == "en"

    # Case-insensitive search + language filter
    matched = client.get(
        "/api/transcriptions",
        params={"search": "MULTILINGUAL", "language": "EN", "page": 1, "page_size": 5},
    )
    assert matched.status_code == 200
    assert matched.json()["total"] == 1
    assert matched.json()["total_pages"] == 1

    # Requesting a page beyond total_pages returns empty items while preserving totals
    beyond = client.get("/api/transcriptions", params={"page": 4, "page_size": 5})
    assert beyond.status_code == 200
    assert beyond.json()["items"] == []
    assert beyond.json()["total"] == 1
    assert beyond.json()["total_pages"] == 1

    # Invalid update payloads return structured 422 validation errors
    invalid_put = client.put(
        f"/api/transcriptions/{created_id}",
        json={"title": "x" * 256, "transcription_text": "Valid updated text."},
    )
    assert invalid_put.status_code == 422
    assert invalid_put.json()["error_code"] == "validation_error"

    negative_duration = client.put(
        f"/api/transcriptions/{created_id}",
        json={
            "title": "Valid Title",
            "transcription_text": "Valid updated text.",
            "duration_seconds": -1.0,
        },
    )
    assert negative_duration.status_code == 422
    assert negative_duration.json()["error_code"] == "validation_error"

    # Missing UUID returns structured 404 across GET/PUT/DELETE
    missing_id = "00000000-0000-0000-0000-000000000999"
    for method, body in (
        ("GET", None),
        ("PUT", {"title": "Missing", "transcription_text": "Does not exist."}),
        ("DELETE", None),
    ):
        missing_resp = client.request(method, f"/api/transcriptions/{missing_id}", json=body)
        assert missing_resp.status_code == 404
        assert missing_resp.json()["error_code"] == "not_found"
