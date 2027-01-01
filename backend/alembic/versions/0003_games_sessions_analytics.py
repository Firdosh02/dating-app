"""Persist games, sessions, answers, and couple activity events.

Revision ID: 0003_games_sessions_analytics
Revises: 0002_auth_users_couples
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_games_sessions_analytics"
down_revision: str | None = "0002_auth_users_couples"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

def upgrade() -> None:
    uid = postgresql.UUID(as_uuid=True); ts = sa.DateTime(timezone=True)
    def stamped(*columns):
        return [*columns, sa.Column("id", uid, primary_key=True), sa.Column("created_at", ts, server_default=sa.text("now()"), nullable=False), sa.Column("updated_at", ts, server_default=sa.text("now()"), nullable=False)]
    op.create_table("games", *stamped(sa.Column("couple_id", uid, sa.ForeignKey("couples.id", ondelete="CASCADE"), nullable=False), sa.Column("title", sa.String(120), nullable=False), sa.Column("description", sa.Text(), nullable=False), sa.Column("category", sa.String(40), nullable=False), sa.Column("game_date", sa.Date(), nullable=False), sa.Column("status", sa.String(20), nullable=False), sa.Column("estimated_duration", sa.Integer(), nullable=False), sa.Column("generation_metadata", postgresql.JSONB(), nullable=False)), sa.UniqueConstraint("couple_id", "game_date", name="uq_games_couple_game_date"))
    op.create_index("ix_games_couple_id", "games", ["couple_id"]); op.create_index("ix_games_category", "games", ["category"]); op.create_index("ix_games_game_date", "games", ["game_date"])
    op.create_table("game_questions", *stamped(sa.Column("game_id", uid, sa.ForeignKey("games.id", ondelete="CASCADE"), nullable=False), sa.Column("question_text", sa.Text(), nullable=False), sa.Column("question_type", sa.String(30), nullable=False), sa.Column("options", postgresql.JSONB(), nullable=False), sa.Column("position", sa.Integer(), nullable=False)), sa.UniqueConstraint("game_id", "position", name="uq_game_question_position"))
    op.create_index("ix_game_questions_game_id", "game_questions", ["game_id"])
    op.create_table("game_sessions", *stamped(sa.Column("game_id", uid, sa.ForeignKey("games.id", ondelete="CASCADE"), nullable=False), sa.Column("couple_id", uid, sa.ForeignKey("couples.id", ondelete="CASCADE"), nullable=False), sa.Column("status", sa.String(20), nullable=False), sa.Column("current_position", sa.Integer(), nullable=False), sa.Column("started_at", ts), sa.Column("completed_at", ts)), sa.UniqueConstraint("game_id", "couple_id", name="uq_session_game_couple"))
    for col in ("game_id", "couple_id", "status"): op.create_index(f"ix_game_sessions_{col}", "game_sessions", [col])
    op.create_table("answers", *stamped(sa.Column("session_id", uid, sa.ForeignKey("game_sessions.id", ondelete="CASCADE"), nullable=False), sa.Column("question_id", uid, sa.ForeignKey("game_questions.id", ondelete="CASCADE"), nullable=False), sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("answer", postgresql.JSONB(), nullable=False)), sa.UniqueConstraint("session_id", "question_id", "user_id", name="uq_answer_user_question"))
    for col in ("session_id",): op.create_index(f"ix_answers_{col}", "answers", [col])
    op.create_table("interaction_events", *stamped(sa.Column("couple_id", uid, sa.ForeignKey("couples.id", ondelete="CASCADE"), nullable=False), sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="SET NULL")), sa.Column("game_id", uid, sa.ForeignKey("games.id", ondelete="SET NULL")), sa.Column("session_id", uid, sa.ForeignKey("game_sessions.id", ondelete="SET NULL")), sa.Column("event_type", sa.String(40), nullable=False), sa.Column("metadata", postgresql.JSONB(), nullable=False)))
    op.create_index("ix_interaction_events_event_type", "interaction_events", ["event_type"]); op.create_index("ix_events_couple_created", "interaction_events", ["couple_id", "created_at"])

def downgrade() -> None:
    op.drop_table("interaction_events"); op.drop_table("answers"); op.drop_table("game_sessions"); op.drop_table("game_questions"); op.drop_table("games")
