from __future__ import annotations

from datetime import datetime
from typing import List

from sqlalchemy import String, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    sent_messages: Mapped[List["Message"]] = relationship(
        back_populates="sender",
        primaryjoin="User.id==Message.sender_id",
        cascade="all,delete-orphan",
        foreign_keys="Message.sender_id",
    )

    received_messages: Mapped[List["Message"]] = relationship(
        back_populates="receiver",
        primaryjoin="User.id==Message.receiver_id",
        cascade="all,delete-orphan",
        foreign_keys="Message.receiver_id",
    )
