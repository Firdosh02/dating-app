from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDTimestampMixin


class CallStatus(StrEnum):
    RINGING = "ringing"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    CANCELLED = "cancelled"
    MISSED = "missed"
    ENDED = "ended"
    FAILED = "failed"


class CallEndReason(StrEnum):
    CALLER_ENDED = "caller_ended"
    RECEIVER_ENDED = "receiver_ended"
    MISSED = "missed"
    DECLINED = "declined"
    CONNECTION_FAILURE = "connection_failure"
    ROOM_FINISHED = "room_finished"
    SYSTEM_TIMEOUT = "system_timeout"


ACTIVE_CALL_STATUSES = (CallStatus.RINGING.value, CallStatus.ACCEPTED.value)


class Call(UUIDTimestampMixin, Base):
    __tablename__ = "calls"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ringing', 'accepted', 'declined', 'cancelled', 'missed', 'ended', 'failed')",
            name="ck_calls_status",
        ),
        CheckConstraint(
            "end_reason IS NULL OR end_reason IN ("
            "'caller_ended', 'receiver_ended', 'missed', 'declined', "
            "'connection_failure', 'room_finished', 'system_timeout'"
            ")",
            name="ck_calls_end_reason",
        ),
        CheckConstraint("call_type IN ('audio')", name="ck_calls_type"),
        CheckConstraint("caller_id <> receiver_id", name="ck_calls_distinct_participants"),
        Index(
            "uq_calls_active_couple",
            "couple_id",
            unique=True,
            postgresql_where=text("status IN ('ringing', 'accepted')"),
            sqlite_where=text("status IN ('ringing', 'accepted')"),
        ),
        Index("ix_calls_couple_created", "couple_id", "created_at"),
        Index("ix_calls_caller_created", "caller_id", "created_at"),
        Index("ix_calls_receiver_created", "receiver_id", "created_at"),
        Index("ix_calls_status_created", "status", "created_at"),
    )

    couple_id: Mapped[UUID] = mapped_column(
        ForeignKey("couples.id", ondelete="CASCADE"), nullable=False, index=True
    )
    caller_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    receiver_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    room_name: Mapped[str] = mapped_column(
        String(120), unique=True, index=True, nullable=False
    )
    call_type: Mapped[str] = mapped_column(
        String(20), default="audio", server_default="audio", nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), default=CallStatus.RINGING.value, server_default="ringing", nullable=False, index=True
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_state_update: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    metadata_json: Mapped[dict] = mapped_column(
        "metadata", JSON().with_variant(JSONB(), "postgresql"), default=dict, nullable=False
    )


class CallWebhookEvent(UUIDTimestampMixin, Base):
    __tablename__ = "call_webhook_events"
    __table_args__ = (
        Index("ix_call_webhook_events_call_id", "call_id"),
    )

    event_id: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    call_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("calls.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    room_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
