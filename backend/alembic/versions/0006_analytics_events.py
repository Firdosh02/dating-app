"""Extend interaction_events for nullable couple_id, deduplication, and analytics indexes.

Revision ID: 0006_analytics_events
Revises: 0005_session_state_constraints
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_analytics_events"
down_revision: str | None = "0005_session_state_constraints"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("interaction_events", "couple_id", existing_type=sa.UUID(), nullable=True)
    op.add_column(
        "interaction_events",
        sa.Column("idempotency_key", sa.String(length=255), nullable=True),
    )
    op.create_unique_constraint(
        "uq_interaction_events_idempotency_key",
        "interaction_events",
        ["idempotency_key"],
    )
    op.create_index(
        "ix_events_couple_type_created",
        "interaction_events",
        ["couple_id", "event_type", "created_at"],
    )
    op.create_index(
        "ix_events_session_type",
        "interaction_events",
        ["session_id", "event_type"],
    )
    op.create_index(
        "ix_events_game_id",
        "interaction_events",
        ["game_id"],
    )
    op.create_index(
        "ix_events_user_created",
        "interaction_events",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_events_user_created", table_name="interaction_events")
    op.drop_index("ix_events_game_id", table_name="interaction_events")
    op.drop_index("ix_events_session_type", table_name="interaction_events")
    op.drop_index("ix_events_couple_type_created", table_name="interaction_events")
    op.drop_constraint(
        "uq_interaction_events_idempotency_key",
        "interaction_events",
        type_="unique",
    )
    op.drop_column("interaction_events", "idempotency_key")
    op.alter_column("interaction_events", "couple_id", existing_type=sa.UUID(), nullable=False)
