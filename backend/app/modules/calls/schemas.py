from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

CallStatusLiteral = Literal[
    "ringing", "accepted", "declined", "cancelled", "missed", "ended", "failed"
]
CallEndReasonLiteral = Literal[
    "caller_ended",
    "receiver_ended",
    "missed",
    "declined",
    "connection_failure",
    "room_finished",
    "system_timeout",
]
CallHistoryFilter = Literal["all", "incoming", "outgoing", "missed", "declined"]


class CreateCallRequest(BaseModel):
    call_type: Literal["audio"] = "audio"
    metadata: dict[str, object] = Field(default_factory=dict)


class ParticipantSummary(BaseModel):
    id: UUID
    display_name: str
    avatar_url: str | None = None


class CallRead(BaseModel):
    id: UUID
    couple_id: UUID
    caller_id: UUID
    receiver_id: UUID
    room_name: str
    call_type: Literal["audio"] = "audio"
    status: CallStatusLiteral
    created_at: datetime
    accepted_at: datetime | None = None
    ended_at: datetime | None = None
    duration_seconds: int | None = None
    end_reason: CallEndReasonLiteral | None = None
    last_state_update: datetime
    caller: ParticipantSummary | None = None
    receiver: ParticipantSummary | None = None


class CallStatusResponse(BaseModel):
    id: UUID
    status: CallStatusLiteral
    accepted_at: datetime | None = None
    ended_at: datetime | None = None
    duration_seconds: int | None = None
    end_reason: CallEndReasonLiteral | None = None
    last_state_update: datetime


class CallTokenResponse(BaseModel):
    call_id: UUID
    livekit_url: str
    room_name: str
    token: str
    expires_at: datetime


class CallHistoryResponse(BaseModel):
    items: list[CallRead] = Field(default_factory=list)
    page: int = 1
    page_size: int = 20
    total: int = 0
    total_pages: int = 0


class CallAnalyticsSummary(BaseModel):
    total_calls: int = 0
    completed_calls: int = 0
    missed_calls: int = 0
    declined_calls: int = 0
    average_call_duration_seconds: float | None = None
