from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

GameType = Literal[
    "couple_trivia", "would_you_rather", "this_or_that", "guess_your_partner", "truth_or_dare"
]


class GameGenerateRequest(BaseModel):
    couple_id: UUID | None = None
    game_type: GameType | None = None

    @model_validator(mode="after")
    def needs_generation_mode(self):
        if self.game_type is None and self.couple_id is None:
            raise ValueError("Provide game_type for on-demand generation or couple_id for legacy daily generation")
        if self.game_type is not None and self.couple_id is not None:
            raise ValueError("Choose either daily generation or on-demand game_type, not both")
        return self


class CoupleIdRequest(BaseModel):
    couple_id: UUID


class GameQuestionRead(BaseModel):
    id: UUID
    question_text: str
    question_type: str
    options: list[str]
    position: int
    content: dict[str, Any] = Field(default_factory=dict)


class GameRead(BaseModel):
    id: UUID
    title: str
    description: str
    category: str
    game_date: str | None
    generation_type: Literal["daily", "on_demand"] = "daily"
    game_type: GameType = "couple_trivia"
    status: str
    generation_status: str = "ready"
    estimated_duration: int
    generation_metadata: dict[str, Any]
    questions: list[GameQuestionRead]


class GameTypeRead(BaseModel):
    game_type: GameType
    name: str
    mechanics: str


class GameGenerateOnDemandRequest(BaseModel):
    game_type: GameType
