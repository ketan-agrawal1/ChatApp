from __future__ import annotations

from typing import Dict, Set, Optional, Any

from fastapi import WebSocket


class ConnectionContext:
    def __init__(self, chat_id: int, user_id: int, username: str, peer_user_id: int, peer_username: str) -> None:
        self.chat_id = chat_id
        self.user_id = user_id
        self.username = username
        self.peer_user_id = peer_user_id
        self.peer_username = peer_username


class ConnectionManager:
    def __init__(self) -> None:
        self.chat_id_to_connections: Dict[int, Set[WebSocket]] = {}
        self.websocket_to_context: Dict[WebSocket, ConnectionContext] = {}

    async def connect(self, websocket: WebSocket, context: ConnectionContext) -> None:
        await websocket.accept()
        self.websocket_to_context[websocket] = context
        self.chat_id_to_connections.setdefault(context.chat_id, set()).add(websocket)

    def disconnect(self, websocket: WebSocket) -> Optional[ConnectionContext]:
        context = self.websocket_to_context.pop(websocket, None)
        if context is not None:
            connections = self.chat_id_to_connections.get(context.chat_id)
            if connections and websocket in connections:
                connections.remove(websocket)
            if connections and len(connections) == 0:
                self.chat_id_to_connections.pop(context.chat_id, None)
        return context

    async def send_json(self, websocket: WebSocket, payload: dict) -> None:
        await websocket.send_json(payload)

    async def broadcast_to_chat(self, chat_id: int, payload: dict) -> None:
        for ws in list(self.chat_id_to_connections.get(chat_id, set())):
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect(ws)
