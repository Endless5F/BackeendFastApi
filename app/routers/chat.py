from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from app.database import get_db
from app.models import User, Room, RoomMember, Message
from app.schemas import RoomCreate, RoomResponse, MessageResponse, MessageCreate
from app.auth import get_current_user

router = APIRouter(prefix="/chat", tags=["聊天"])


@router.post("/rooms", response_model=RoomResponse)
async def create_room(
    room_data: RoomCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    new_room = Room(
        name=room_data.name,
        description=room_data.description,
        is_private=1 if room_data.is_private else 0,
        created_by=current_user.id
    )
    db.add(new_room)
    await db.flush()

    room_member = RoomMember(room_id=new_room.id, user_id=current_user.id)
    db.add(room_member)
    await db.commit()
    await db.refresh(new_room)
    return new_room


@router.get("/rooms", response_model=List[RoomResponse])
async def get_rooms(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Room).join(RoomMember).where(RoomMember.user_id == current_user.id)
    )
    rooms = result.scalars().all()
    return rooms


@router.post("/rooms/{room_id}/join")
async def join_room(
    room_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(Room).where(Room.id == room_id))
    room = result.scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="房间不存在")

    result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id,
            RoomMember.user_id == current_user.id
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="已加入该房间")

    room_member = RoomMember(room_id=room_id, user_id=current_user.id)
    db.add(room_member)
    await db.commit()
    return {"message": "成功加入房间"}


@router.get("/rooms/{room_id}/messages", response_model=List[MessageResponse])
async def get_messages(
    room_id: int,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id,
            RoomMember.user_id == current_user.id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="无权访问该房间")

    result = await db.execute(
        select(Message, User.username)
        .join(User, Message.user_id == User.id)
        .where(Message.room_id == room_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    messages = result.all()

    return [
        MessageResponse(
            id=msg.id,
            content=msg.content,
            user_id=msg.user_id,
            room_id=msg.room_id,
            created_at=msg.created_at,
            username=username
        )
        for msg, username in messages
    ][::-1]


@router.get("/public-rooms", response_model=List[RoomResponse])
async def get_public_rooms(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(Room).where(Room.is_private == 0))
    rooms = result.scalars().all()
    return rooms
