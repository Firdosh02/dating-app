"""Add LiveKit voice calls and idempotent webhook event log.

Revision ID: 0009_livekit_voice_calls
Revises: 0008_multi_game_platform
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0009_livekit_voice_calls"
down_revision: str | None = "0008_multi_game_platform"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    uid = postgresql.UUID(as_uuid=True)
    ts = sa.DateTime(timezone=True)

    op.create_table(
        "calls",
        sa.Column("id", uid, primary_key=True),
        sa.Column("couple_id", uid, sa.ForeignKey("couples.id", ondelete="CASCADE"), nullable=False),
        sa.Column("caller_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("receiver_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("room_name", sa.String(length=120), nullable=False),
        sa.Column("call_type", sa.String(length=20), server_default="audio", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="ringing", nullable=False),
        sa.Column("accepted_at", ts, nullable=True),
        sa.Column("ended_at", ts, nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("end_reason", sa.String(length=40), nullable=True),
        sa.Column("last_state_update", ts, server_default=sa.text("now()"), nullable=False),
        sa.Column("metadata", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", ts, server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", ts, server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("room_name", name="uq_calls_room_name"),
        sa.CheckConstraint(
            "status IN ('ringing', 'accepted', 'declined', 'cancelled', 'missed', 'ended', 'failed')",
            name="ck_calls_status",
        ),
        sa.CheckConstraint(
            "end_reason IS NULL OR end_reason IN ("
            "'caller_ended', 'receiver_ended', 'missed', 'declined', "
            "'connection_failure', 'room_finished', 'system_timeout'"
            ")",
            name="ck_calls_end_reason",
        ),
        sa.CheckConstraint("call_type IN ('audio')", name="ck_calls_type"),
        sa.CheckConstraint("caller_id <> receiver_id", name="ck_calls_distinct_participants"),
    )
    op.create_index("ix_calls_couple_id", "calls", ["couple_id"])
    op.create_index("ix_calls_caller_id", "calls", ["caller_id"])
    op.create_index("ix_calls_receiver_id", "calls", ["receiver_id"])
    op.create_index("ix_calls_room_name", "calls", ["room_name"], unique=True)
    op.create_index("ix_calls_status", "calls", ["status"])
    op.create_index("ix_calls_couple_created", "calls", ["couple_id", "created_at"])
    op.create_index("ix_calls_caller_created", "calls", ["caller_id", "created_at"])
    op.create_index("ix_calls_receiver_created", "calls", ["receiver_id", "created_at"])
    op.create_index("ix_calls_status_created", "calls", ["status", "created_at"])
    op.create_index(
        "uq_calls_active_couple",
        "calls",
        ["couple_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('ringing', 'accepted')"),
    )

    op.create_table(
        "call_webhook_events",
        sa.Column("id", uid, primary_key=True),
        sa.Column("event_id", sa.String(length=120), nullable=False),
        sa.Column("call_id", uid, sa.ForeignKey("calls.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("room_name", sa.String(length=120), nullable=True),
        sa.Column("created_at", ts, server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", ts, server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("event_id", name="uq_call_webhook_events_event_id"),
    )
    op.create_index("ix_call_webhook_events_call_id", "call_webhook_events", ["call_id"])


def downgrade() -> None:
    op.drop_index("ix_call_webhook_events_call_id", table_name="call_webhook_events")
    op.drop_table("call_webhook_events")
    op.drop_index("uq_calls_active_couple", table_name="calls")
    op.drop_index("ix_calls_status_created", table_name="calls")
    op.drop_index("ix_calls_receiver_created", table_name="calls")
    op.drop_index("ix_calls_caller_created", table_name="calls")
    op.drop_index("ix_calls_couple_created", table_name="calls")
    op.drop_index("ix_calls_status", table_name="calls")
    op.drop_index("ix_calls_room_name", table_name="calls")
    op.drop_index("ix_calls_receiver_id", table_name="calls")
    op.drop_index("ix_calls_caller_id", table_name="calls")
    op.drop_index("ix_calls_couple_id", table_name="calls")
    op.drop_table("calls")
