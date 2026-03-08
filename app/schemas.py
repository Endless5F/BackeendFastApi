from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional, List


class UserBase(BaseModel):
    username: str
    email: EmailStr


class UserCreate(UserBase):
    password: str


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(UserBase):
    id: int
    avatar: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class RoomBase(BaseModel):
    name: str
    description: Optional[str] = None
    is_private: bool = False


class RoomCreate(RoomBase):
    pass


class RoomResponse(RoomBase):
    id: int
    created_by: int
    created_at: datetime

    class Config:
        from_attributes = True


class MessageBase(BaseModel):
    content: str


class MessageCreate(MessageBase):
    room_id: int


class MessageResponse(MessageBase):
    id: int
    user_id: int
    room_id: int
    created_at: datetime
    username: Optional[str] = None

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    username: Optional[str] = None


class WebSocketMessage(BaseModel):
    type: str
    room_id: int
    content: Optional[str] = None
    user_id: Optional[int] = None
    username: Optional[str] = None
