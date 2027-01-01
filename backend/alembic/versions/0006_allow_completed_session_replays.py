"""Allow replay after the previous session is no longer active.

Revision ID: 0006_allow_session_replays
Revises: 0005_session_state_constraints
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_allow_session_replays"
down_revision: str | None = "0005_session_state_constraints"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("uq_session_game_couple", "game_sessions", type_="unique")
    op.create_index(
        "uq_session_active_game_couple",
        "game_sessions",
        ["game_id", "couple_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('waiting', 'active')"),
        sqlite_where=sa.text("status IN ('waiting', 'active')"),
    )


def downgrade() -> None:
    op.drop_index("uq_session_active_game_couple", table_name="game_sessions")
    op.create_unique_constraint(
        "uq_session_game_couple", "game_sessions", ["game_id", "couple_id"]
    )
