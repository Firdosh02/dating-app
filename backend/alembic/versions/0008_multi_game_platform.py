"""Add on-demand game types and persisted game-specific results.

Revision ID: 0008_multi_game_platform
Revises: 0007_merge_heads
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0008_multi_game_platform"
down_revision: str | Sequence[str] | None = "0007_merge_heads"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("uq_games_couple_game_date", "games", type_="unique")
    op.alter_column("games", "game_date", existing_type=sa.Date(), nullable=True)
    op.add_column("games", sa.Column("generation_type", sa.String(20), server_default="daily", nullable=False))
    op.add_column("games", sa.Column("game_type", sa.String(40), server_default="couple_trivia", nullable=False))
    op.add_column("games", sa.Column("idempotency_key", sa.String(255), nullable=True))
    op.add_column("games", sa.Column("generation_status", sa.String(20), server_default="ready", nullable=False))
    op.execute("UPDATE games SET game_type = category")
    op.create_index(
        "uq_games_daily_couple_date", "games", ["couple_id", "game_date"], unique=True,
        postgresql_where=sa.text("generation_type = 'daily'"),
        sqlite_where=sa.text("generation_type = 'daily'"),
    )
    op.create_index(
        "uq_games_couple_idempotency", "games", ["couple_id", "idempotency_key"], unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
        sqlite_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.create_index("ix_games_generation_type", "games", ["generation_type"])
    op.create_index("ix_games_game_type", "games", ["game_type"])
    op.add_column("game_questions", sa.Column("content", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False))
    op.add_column("game_sessions", sa.Column("results", postgresql.JSONB(), nullable=True))
    op.add_column("session_participants", sa.Column("joined_order", sa.Integer(), server_default="0", nullable=False))
    op.execute(
        "UPDATE session_participants AS participant SET joined_order = ordered.position "
        "FROM (SELECT id, row_number() OVER (PARTITION BY session_id ORDER BY created_at, id) AS position "
        "FROM session_participants) AS ordered WHERE participant.id = ordered.id"
    )
    op.create_unique_constraint(
        "uq_session_joined_order", "session_participants", ["session_id", "joined_order"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_session_joined_order", "session_participants", type_="unique")
    op.drop_column("session_participants", "joined_order")
    op.drop_column("game_sessions", "results")
    op.drop_column("game_questions", "content")
    op.drop_index("ix_games_game_type", table_name="games")
    op.drop_index("ix_games_generation_type", table_name="games")
    op.drop_index("uq_games_couple_idempotency", table_name="games")
    op.drop_index("uq_games_daily_couple_date", table_name="games")
    op.drop_column("games", "generation_status")
    op.drop_column("games", "idempotency_key")
    op.drop_column("games", "game_type")
    op.drop_column("games", "generation_type")
    op.alter_column("games", "game_date", existing_type=sa.Date(), nullable=False)
    op.create_unique_constraint("uq_games_couple_game_date", "games", ["couple_id", "game_date"])
