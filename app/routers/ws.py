from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionMaker
from app.services.connection_manager import ConnectionManager, ConnectionContext
from app.services.chat_service import (
    get_or_create_user,
    get_or_create_chat,
    save_message,
    fetch_recent_messages,
)

router = APIRouter()
manager = ConnectionManager()


@router.websocket("/ws")
async def websocket_chat(
    websocket: WebSocket,
    username: str = Query("guest"),
    peer: str = Query("guest"),
) -> None:
    # Prepare DB and domain context
    async with AsyncSessionMaker() as session:  # type: AsyncSession
        user = await get_or_create_user(session, username)
        peer_user = await get_or_create_user(session, peer)
        chat = await get_or_create_chat(session, user.id, peer_user.id)

    context = ConnectionContext(
        chat_id=chat.id,
        user_id=user.id,
        username=user.username,
        peer_user_id=peer_user.id,
        peer_username=peer_user.username,
    )

    await manager.connect(websocket, context)

    try:
        # Send recent history on join
        async with AsyncSessionMaker() as session:
            history = await fetch_recent_messages(session, chat.id, limit=50)
        await manager.send_json(
            websocket,
            {
                "type": "history",
                "chatId": chat.id,
                "messages": [
                    {
                        "id": m.id,
                        "senderId": m.sender_id,
                        "receiverId": m.receiver_id,
                        "content": m.content,
                        "createdAt": m.created_at.isoformat() if isinstance(m.created_at, datetime) else str(m.created_at),
                    }
                    for m in history
                ],
            },
        )

        while True:
            data = await websocket.receive_text()
            try:
                payload = json.loads(data)
            except Exception:
                payload = {"type": "chat", "message": data}

            if payload.get("type") == "chat":
                text = str(payload.get("message", "")).strip()
                if not text:
                    continue
                async with AsyncSessionMaker() as session:
                    saved = await save_message(
                        session=session,
                        chat_id=context.chat_id,
                        sender_id=context.user_id,
                        receiver_id=context.peer_user_id,
                        content=text,
                    )
                await manager.broadcast_to_chat(
                    context.chat_id,
                    {
                        "type": "chat",
                        "chatId": context.chat_id,
                        "senderId": context.user_id,
                        "senderUsername": context.username,
                        "receiverId": context.peer_user_id,
                        "receiverUsername": context.peer_username,
                        "message": text,
                        "createdAt": saved.created_at.isoformat() if isinstance(saved.created_at, datetime) else str(saved.created_at),
                    },
                )
            else:
                await manager.send_json(websocket, {"type": "system", "message": "Unknown message type."})

    except WebSocketDisconnect:
        context = manager.disconnect(websocket)
        # Optionally notify others about disconnect
        if context is not None:
            await manager.broadcast_to_chat(
                context.chat_id,
                {"type": "system", "message": f"{context.username} left."},
            )
