from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import json
from typing import Dict, Set

from app.database import async_session_maker
from app.models import User, Room, RoomMember, Message
from app.auth import jwt, SECRET_KEY, ALGORITHM

router = APIRouter(tags=["WebSocket"])

active_connections: Dict[int, Set[WebSocket]] = {}


async def get_user_from_token(token: str) -> User | None:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if not username:
            return None
        async with async_session_maker() as db:
            result = await db.execute(select(User).where(User.username == username))
            return result.scalar_one_or_none()
    except Exception:
        return None


async def broadcast_to_room(room_id: int, message: dict):
    if room_id in active_connections:
        dead_connections = set()
        for connection in active_connections[room_id]:
            try:
                await connection.send_json(message)
            except Exception:
                dead_connections.add(connection)
        active_connections[room_id] -= dead_connections


@router.websocket("/ws/{room_id}")
async def websocket_endpoint(websocket: WebSocket, room_id: int):
    await websocket.accept()

    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001, reason="未提供认证令牌")
        return

    user = await get_user_from_token(token)
    if not user:
        await websocket.close(code=4002, reason="无效的认证令牌")
        return

    async with async_session_maker() as db:
        result = await db.execute(
            select(RoomMember).where(
                RoomMember.room_id == room_id,
                RoomMember.user_id == user.id
            )
        )
        if not result.scalar_one_or_none():
            await websocket.close(code=4003, reason="无权访问该房间")
            return

    if room_id not in active_connections:
        active_connections[room_id] = set()
    active_connections[room_id].add(websocket)

    try:
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)

            if message_data.get("type") == "message":
                content = message_data.get("content", "").strip()
                if not content:
                    continue

                async with async_session_maker() as db:
                    new_message = Message(
                        content=content,
                        user_id=user.id,
                        room_id=room_id
                    )
                    db.add(new_message)
                    await db.commit()
                    await db.refresh(new_message)

                await broadcast_to_room(room_id, {
                    "type": "message",
                    "id": new_message.id,
                    "room_id": room_id,
                    "user_id": user.id,
                    "username": user.username,
                    "content": content,
                    "created_at": new_message.created_at.isoformat()
                })

    except WebSocketDisconnect:
        if room_id in active_connections:
            active_connections[room_id].discard(websocket)
            if not active_connections[room_id]:
                del active_connections[room_id]
    except Exception as e:
        if room_id in active_connections:
            active_connections[room_id].discard(websocket)
