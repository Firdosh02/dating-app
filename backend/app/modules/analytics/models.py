from enum import StrEnum
from uuid import UUID

from sqlalchemy import JSON, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDTimestampMixin


class AnalyticsEventType(StrEnum):
    USER_REGISTERED = "user_registered"
    COUPLE_CREATED = "couple_created"
    PARTNER_JOINED = "partner_joined"
    INTERESTS_UPDATED = "interests_updated"
    GAME_GENERATED = "game_generated"
    GAME_STARTED = "game_started"
    GAME_COMPLETED = "game_completed"
    GAME_ABANDONED = "game_abandoned"
    QUESTION_ANSWERED = "question_answered"
    SESSION_DURATION = "session_duration"
    PARTNER_DISCONNECTED = "partner_disconnected"


class InteractionEvent(UUIDTimestampMixin, Base):
    __tablename__ = "interaction_events"
    __table_args__ = (
        Index("ix_events_couple_created", "couple_id", "created_at"),
        Index("ix_events_couple_type_created", "couple_id", "event_type", "created_at"),
        Index("ix_events_session_type", "session_id", "event_type"),
        Index("ix_events_game_id", "game_id"),
        Index("ix_events_user_created", "user_id", "created_at"),
    )

    couple_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("couples.id", ondelete="CASCADE"), nullable=True
    )
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    game_id: Mapped[UUID | None] = mapped_column(ForeignKey("games.id", ondelete="SET NULL"))
    session_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="SET NULL")
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(
        String(255), nullable=True, unique=True
    )
    metadata_json: Mapped[dict] = mapped_column(
        "metadata", JSON().with_variant(JSONB(), "postgresql"), default=dict, nullable=False
    )
