from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

GameCategory = Literal[
    "would_you_rather", "couple_trivia", "guess_your_partner", "truth_or_dare", "this_or_that"
]


class GeneratedQuestion(BaseModel):
    question_text: str = Field(min_length=8, max_length=500)
    question_type: Literal[
        "multiple_choice", "open_ended", "truth", "dare", "this_or_that",
        "would_you_rather", "guess_your_partner", "truth_or_dare",
    ]
    options: list[str] = Field(default_factory=list, max_length=6)
    truth_prompt: str | None = Field(default=None, min_length=8, max_length=500)
    dare_prompt: str | None = Field(default=None, min_length=8, max_length=500)

    @field_validator("options")
    @classmethod
    def valid_options(cls, value, info):
        kind = info.data.get("question_type")
        if kind in {"multiple_choice", "this_or_that", "would_you_rather", "guess_your_partner"} and len(value) < 2:
            raise ValueError("Choice questions need at least two options")
        if kind == "truth_or_dare" and {item.casefold() for item in value} != {"truth", "dare"}:
            raise ValueError("Truth or Dare options must be Truth and Dare")
        if len(set(value)) != len(value):
            raise ValueError("Question options must be unique")
        return value

    @model_validator(mode="after")
    def validate_truth_or_dare(self):
        if self.question_type == "truth_or_dare" and not (self.truth_prompt and self.dare_prompt):
            raise ValueError("Truth or Dare questions require both safe prompt variants")
        return self


class GeneratedGame(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=10, max_length=1000)
    category: GameCategory
    estimated_duration: int = Field(ge=3, le=90)
    questions: list[GeneratedQuestion] = Field(min_length=5, max_length=10)

    @model_validator(mode="after")
    def validate_game_mechanics(self):
        expected = {
            "would_you_rather": "would_you_rather",
            "this_or_that": "this_or_that",
            "guess_your_partner": "guess_your_partner",
            "truth_or_dare": "truth_or_dare",
        }.get(self.category)
        if expected and any(question.question_type != expected for question in self.questions):
            raise ValueError(f"{self.category} requires {expected} questions")
        if self.category == "couple_trivia" and any(
            question.question_type != "multiple_choice" for question in self.questions
        ):
            raise ValueError("Couple Trivia requires multiple choice questions")
        if self.category in {"would_you_rather", "this_or_that"} and any(
            len(question.options) != 2 for question in self.questions
        ):
            raise ValueError("This game type requires exactly two options per question")
        return self


class GameQuestionRead(BaseModel):
    id: str
    question_text: str
    question_type: str
    options: list[str]
    position: int


class GameRead(BaseModel):
    id: str
    title: str
    description: str
    category: str
    game_date: str
    status: str
    estimated_duration: int
    generation_metadata: dict[str, Any]
    questions: list[GameQuestionRead]
