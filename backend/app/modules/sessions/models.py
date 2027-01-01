from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDTimestampMixin


class GameSession(UUIDTimestampMixin, Base):
    __tablename__ = "game_sessions"
    __table_args__ = (
        Index(
            "uq_session_active_game_couple",
            "game_id",
            "couple_id",
            unique=True,
            postgresql_where=text("status IN ('waiting', 'active')"),
            sqlite_where=text("status IN ('waiting', 'active')"),
        ),
        CheckConstraint(
            "status IN ('waiting', 'active', 'completed', 'abandoned')",
            name="ck_game_session_status",
        ),
        CheckConstraint("current_position >= 1", name="ck_game_session_position_positive"),
    )
    game_id: Mapped[UUID] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), nullable=False, index=True)
    couple_id: Mapped[UUID] = mapped_column(ForeignKey("couples.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default="waiting", nullable=False, index=True)
    current_position: Mapped[int] = mapped_column(default=1, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    results: Mapped[dict | None] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    answers: Mapped[list[Answer]] = relationship(back_populates="session", cascade="all, delete-orphan")
    participants: Mapped[list[SessionParticipant]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class SessionParticipant(UUIDTimestampMixin, Base):
    __tablename__ = "session_participants"
    __table_args__ = (
        UniqueConstraint("session_id", "user_id", name="uq_session_participant"),
        UniqueConstraint("session_id", "joined_order", name="uq_session_joined_order"),
    )

    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    joined_order: Mapped[int] = mapped_column(default=0, server_default="0", nullable=False)
    session: Mapped[GameSession] = relationship(back_populates="participants")

class Answer(UUIDTimestampMixin, Base):
    __tablename__ = "answers"
    __table_args__ = (UniqueConstraint("session_id", "question_id", "user_id", name="uq_answer_user_question"),)
    session_id: Mapped[UUID] = mapped_column(ForeignKey("game_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id: Mapped[UUID] = mapped_column(ForeignKey("game_questions.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    answer: Mapped[dict] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=False
    )
    session: Mapped[GameSession] = relationship(back_populates="answers")
