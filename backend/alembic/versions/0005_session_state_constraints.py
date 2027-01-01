"""Constrain persisted gameplay state values.

Revision ID: 0005_session_state_constraints
Revises: 0004_session_participants
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0005_session_state_constraints"
down_revision: str | None = "0004_session_participants"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_game_session_status",
        "game_sessions",
        "status IN ('waiting', 'active', 'completed', 'abandoned')",
    )
    op.create_check_constraint(
        "ck_game_session_position_positive", "game_sessions", "current_position >= 1"
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_game_session_position_positive", "game_sessions", type_="check"
    )
    op.drop_constraint("ck_game_session_status", "game_sessions", type_="check")
