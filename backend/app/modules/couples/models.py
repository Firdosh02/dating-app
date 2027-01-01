from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDTimestampMixin


class Couple(UUIDTimestampMixin, Base):
    __tablename__ = "couples"

    name: Mapped[str] = mapped_column(String(100), nullable=False, default="Our couple")
    invite_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    members: Mapped[list[CoupleMember]] = relationship(
        back_populates="couple", cascade="all, delete-orphan"
    )


class CoupleMember(UUIDTimestampMixin, Base):
    __tablename__ = "couple_members"
    __table_args__ = (
        UniqueConstraint("couple_id", "user_id", name="uq_couple_member_pair"),
        Index(
            "uq_couple_members_active_user",
            "user_id",
            unique=True,
            postgresql_where=text("is_active"),
            sqlite_where=text("is_active = 1"),
        ),
    )

    couple_id: Mapped[UUID] = mapped_column(
        ForeignKey("couples.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    couple: Mapped[Couple] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="memberships")


from app.modules.users.models import User
