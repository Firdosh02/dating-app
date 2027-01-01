from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class InterestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    slug: str
    name: str


class UserProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: EmailStr
    display_name: str
    interests: list[InterestRead]

    @field_validator("interests", mode="before")
    @classmethod
    def unwrap_interests(cls, value):
        return [item.interest if hasattr(item, "interest") else item for item in value]


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)


class InterestsUpdate(BaseModel):
    interests: list[str] = Field(max_length=30)
