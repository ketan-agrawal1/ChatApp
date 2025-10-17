from __future__ import annotations

from datetime import datetime
from typing import List

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Chat(Base):
    __tablename__ = "chats"
    __table_args__ = (
        # Ensure one chat per user pair (order-normalized at creation)
        UniqueConstraint("user_one_id", "user_two_id", name="uq_chat_user_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_one_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    user_two_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user_one: Mapped["User"] = relationship(foreign_keys=[user_one_id])
    user_two: Mapped["User"] = relationship(foreign_keys=[user_two_id])

    messages: Mapped[List["Message"]] = relationship(back_populates="chat", cascade="all,delete-orphan")
