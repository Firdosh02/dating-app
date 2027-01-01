from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CoupleCreate(BaseModel):
    name: str = Field(default="Our couple", min_length=1, max_length=100)


class CoupleInvite(BaseModel):
    id: UUID
    invite_code: str


class AcceptInvitation(BaseModel):
    invite_code: str = Field(min_length=8, max_length=32)


class CoupleMemberRead(BaseModel):
    id: UUID
    display_name: str
    email: str
    joined_at: datetime


class CoupleRead(BaseModel):
    id: UUID
    name: str
    members: list[CoupleMemberRead]


class CoupleCreated(CoupleRead):
    invite_code: str
