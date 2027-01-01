from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import JSON, Date, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDTimestampMixin


class Game(UUIDTimestampMixin, Base):
    __tablename__ = "games"
    __table_args__ = (
        Index(
            "uq_games_daily_couple_date",
            "couple_id",
            "game_date",
            unique=True,
            postgresql_where=text("generation_type = 'daily'"),
            sqlite_where=text("generation_type = 'daily'"),
        ),
        Index(
            "uq_games_couple_idempotency",
            "couple_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
            sqlite_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    couple_id: Mapped[UUID] = mapped_column(ForeignKey("couples.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    game_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    generation_type: Mapped[str] = mapped_column(
        String(20), default="daily", server_default="daily", nullable=False, index=True
    )
    game_type: Mapped[str] = mapped_column(
        String(40), default="couple_trivia", server_default="couple_trivia", nullable=False, index=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(255))
    generation_status: Mapped[str] = mapped_column(
        String(20), default="ready", server_default="ready", nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), default="ready", nullable=False)
    estimated_duration: Mapped[int] = mapped_column(Integer, nullable=False)
    generation_metadata: Mapped[dict] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), default=dict, nullable=False
    )
    questions: Mapped[list[GameQuestion]] = relationship(back_populates="game", cascade="all, delete-orphan", order_by="GameQuestion.position")


class GameQuestion(UUIDTimestampMixin, Base):
    __tablename__ = "game_questions"
    __table_args__ = (UniqueConstraint("game_id", "position", name="uq_game_question_position"),)

    game_id: Mapped[UUID] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), nullable=False, index=True)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(String(30), nullable=False)
    options: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), default=list, nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[dict] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        server_default=text("'{}'"),
        nullable=False,
    )
    game: Mapped[Game] = relationship(back_populates="questions")
