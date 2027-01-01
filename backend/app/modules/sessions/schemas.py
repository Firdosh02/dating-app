from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AnswerSubmit(BaseModel):
    question_id: UUID
    answer: dict[str, Any] = Field(min_length=1, max_length=20)


class TruthDareSelect(BaseModel):
    choice: Literal["truth", "dare"]


class TruthResponse(BaseModel):
    response: str = Field(min_length=1, max_length=2000)


class DareCompletion(BaseModel):
    completed: Literal[True]


class PassPrompt(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


class QuestionState(BaseModel):
    id: UUID
    question_text: str
    question_type: str
    options: list[str]
    position: int
    content: dict[str, Any] = Field(default_factory=dict)


class SessionRead(BaseModel):
    id: UUID
    game_id: UUID
    couple_id: UUID
    status: Literal["waiting", "active", "completed", "abandoned"]
    current_position: int
    question_count: int
    game_type: str = "couple_trivia"
    expected_action: str = "answer"
    started_at: datetime | None
    completed_at: datetime | None
    participants: list[dict[str, Any]]
    current_question: QuestionState | None
    own_answer_submitted: bool
    partner_answer_submitted: bool
    revealed_answers: list[dict[str, Any]] | None = None
    results: dict[str, Any] | None = None


class ActiveSessionSummary(BaseModel):
    session_id: UUID
    game_id: UUID
    game_title: str
    game_type: str
    generation_type: str
    status: Literal["waiting", "active"]
    participant_count: int
    partner_waiting: bool
    room_code: str


class SessionResult(SessionRead):
    answers: list[dict[str, Any]]


class JoinResponse(BaseModel):
    session: SessionRead
    joined: bool


class StartResponse(BaseModel):
    session: SessionRead
    ready: bool
    started: bool


class NextResponse(BaseModel):
    session: SessionRead


class ClientEventBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class JoinSessionEvent(ClientEventBase):
    event: Literal["join_session"]


class LeaveSessionEvent(ClientEventBase):
    event: Literal["leave_session"]


class StartGameEvent(ClientEventBase):
    event: Literal["start_game"]


class SubmitAnswerEvent(ClientEventBase):
    event: Literal["submit_answer"]
    question_id: UUID
    answer: dict[str, Any] = Field(min_length=1, max_length=20)


class SelectTruthDareEvent(ClientEventBase):
    event: Literal["select_truth_dare"]
    choice: Literal["truth", "dare"]


class TruthResponseEvent(ClientEventBase):
    event: Literal["truth_response"]
    response: str = Field(min_length=1, max_length=2000)


class DareCompleteEvent(ClientEventBase):
    event: Literal["dare_complete"]


class PassPromptEvent(ClientEventBase):
    event: Literal["pass_prompt"]
    reason: str | None = Field(default=None, max_length=300)


class NextQuestionEvent(ClientEventBase):
    event: Literal["next_question"]


class RequestSessionStateEvent(ClientEventBase):
    event: Literal["request_session_state"]


class HeartbeatEvent(ClientEventBase):
    event: Literal["heartbeat"]


ClientEvent = (
    JoinSessionEvent
    | LeaveSessionEvent
    | StartGameEvent
    | SubmitAnswerEvent
    | SelectTruthDareEvent
    | TruthResponseEvent
    | DareCompleteEvent
    | PassPromptEvent
    | NextQuestionEvent
    | RequestSessionStateEvent
    | HeartbeatEvent
)


class ServerEvent(BaseModel):
    event: str
    session_id: UUID
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime
