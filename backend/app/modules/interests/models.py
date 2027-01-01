from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDTimestampMixin


class Interest(UUIDTimestampMixin, Base):
    __tablename__ = "interests"

    slug: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    user_interests: Mapped[list[UserInterest]] = relationship(
        back_populates="interest", cascade="all, delete-orphan"
    )


from app.modules.users.models import UserInterest
