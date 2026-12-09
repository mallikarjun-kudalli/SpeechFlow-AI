"""Create transcriptions table.

Revision ID: 0001_create_transcriptions
Revises:
Create Date: 2026-12-09 01:15:00

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = "0001_create_transcriptions"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the transcriptions table and query indexes."""
    op.create_table(
        "transcriptions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column(
            "transcription_text",
            sa.Text().with_variant(mysql.MEDIUMTEXT(), "mysql"),
            nullable=False,
        ),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("duration_seconds", sa.Float(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "duration_seconds >= 0",
            name="duration_non_negative",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_transcriptions"),
    )
    op.create_index(
        "ix_transcriptions_created_at",
        "transcriptions",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        "ix_transcriptions_language",
        "transcriptions",
        ["language"],
        unique=False,
    )
    op.create_index(
        "ix_transcriptions_language_created_at",
        "transcriptions",
        ["language", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_transcriptions_title",
        "transcriptions",
        ["title"],
        unique=False,
    )


def downgrade() -> None:
    """Drop the transcriptions table and its indexes."""
    op.drop_index("ix_transcriptions_title", table_name="transcriptions")
    op.drop_index("ix_transcriptions_language_created_at", table_name="transcriptions")
    op.drop_index("ix_transcriptions_language", table_name="transcriptions")
    op.drop_index("ix_transcriptions_created_at", table_name="transcriptions")
    op.drop_table("transcriptions")
