from __future__ import annotations

from typing import List, Tuple, Optional
from datetime import datetime

from sqlalchemy import select, and_, or_, asc, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.chat import Chat
from app.models.message import Message


async def get_or_create_user(session: AsyncSession, username: str) -> User:
    username_norm = username.strip()
    if not username_norm:
        raise ValueError("Username must be non-empty")

    result = await session.execute(select(User).where(User.username == username_norm))
    user: Optional[User] = result.scalars().first()
    if user is not None:
        return user

    user = User(username=username_norm)
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def get_or_create_chat(session: AsyncSession, user_a_id: int, user_b_id: int) -> Chat:
    # Normalize order so (A,B) and (B,A) are the same chat
    user_one_id, user_two_id = (user_a_id, user_b_id) if user_a_id < user_b_id else (user_b_id, user_a_id)

    result = await session.execute(
        select(Chat).where(and_(Chat.user_one_id == user_one_id, Chat.user_two_id == user_two_id))
    )
    chat: Optional[Chat] = result.scalars().first()
    if chat is not None:
        return chat

    chat = Chat(user_one_id=user_one_id, user_two_id=user_two_id)
    session.add(chat)
    await session.commit()
    await session.refresh(chat)
    return chat


async def save_message(
    session: AsyncSession,
    chat_id: int,
    sender_id: int,
    receiver_id: int,
    content: str,
) -> Message:
    message = Message(chat_id=chat_id, sender_id=sender_id, receiver_id=receiver_id, content=content)
    session.add(message)
    await session.commit()
    await session.refresh(message)
    return message


async def fetch_recent_messages(
    session: AsyncSession, chat_id: int, limit: int = 50
) -> List[Message]:
    result = await session.execute(
        select(Message).where(Message.chat_id == chat_id).order_by(asc(Message.created_at)).limit(limit)
    )
    return list(result.scalars().all())
