"""Persist gameplay participants and readiness.

Revision ID: 0004_session_participants
Revises: 0003_games_sessions_analytics
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004_session_participants"
down_revision: str | None = "0003_games_sessions_analytics"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    uid = postgresql.UUID(as_uuid=True)
    timestamp = sa.DateTime(timezone=True)
    op.create_table(
        "session_participants",
        sa.Column("session_id", uid, sa.ForeignKey("game_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ready_at", timestamp, nullable=True),
        sa.Column("id", uid, primary_key=True),
        sa.Column("created_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("session_id", "user_id", name="uq_session_participant"),
    )
    op.create_index("ix_session_participants_session_id", "session_participants", ["session_id"])
    op.create_index("ix_session_participants_user_id", "session_participants", ["user_id"])


def downgrade() -> None:
    op.drop_table("session_participants")
