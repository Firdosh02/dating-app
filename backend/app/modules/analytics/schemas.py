from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

AnalyticsPeriod = Literal["7d", "30d", "90d", "all"]


class DateRangeMeta(BaseModel):
    period: AnalyticsPeriod | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None


class AnalyticsOverviewResponse(BaseModel):
    couple_id: UUID
    date_range: DateRangeMeta
    total_games_generated: int = 0
    total_games_started: int = 0
    total_games_completed: int = 0
    total_questions_answered: int = 0
    total_sessions_abandoned: int = 0
    average_game_duration_seconds: float | None = None
    game_completion_rate: float = 0.0


class EngagementTrendPoint(BaseModel):
    date: str
    games_started: int = 0
    games_completed: int = 0
    games_abandoned: int = 0
    questions_answered: int = 0


class CategoryCount(BaseModel):
    category: str
    count: int = 0
    percentage: float = 0.0


class ActivityItem(BaseModel):
    id: UUID
    event_type: str
    created_at: datetime
    game_id: UUID | None = None
    game_title: str | None = None
    game_category: str | None = None
    session_id: UUID | None = None
    description: str
    partner_name: str | None = None
    user_id: UUID | None = None


class CoupleAnalyticsResponse(BaseModel):
    couple_id: UUID
    couple_name: str
    date_range: DateRangeMeta
    total_games_played_together: int = 0
    total_questions_answered_together: int = 0
    most_played_categories: list[CategoryCount] = Field(default_factory=list)
    engagement_trends: list[EngagementTrendPoint] = Field(default_factory=list)
    recent_shared_activity: list[ActivityItem] = Field(default_factory=list)


class GameCategoryBreakdown(BaseModel):
    category: str
    games_generated: int = 0
    games_started: int = 0
    games_completed: int = 0
    games_abandoned: int = 0
    completion_rate: float = 0.0
    average_duration_seconds: float | None = None
    share_percentage: float = 0.0


class GameParticipationStats(BaseModel):
    total_sessions: int = 0
    two_partner_sessions: int = 0
    solo_sessions: int = 0
    participation_rate: float = 0.0


class GameAnalyticsResponse(BaseModel):
    couple_id: UUID
    date_range: DateRangeMeta
    generated_count: int = 0
    started_count: int = 0
    completed_count: int = 0
    abandoned_count: int = 0
    average_session_duration_seconds: float | None = None
    completion_rate: float = 0.0
    categories: list[GameCategoryBreakdown] = Field(default_factory=list)
    participation: GameParticipationStats = Field(default_factory=GameParticipationStats)
    games_by_type: dict[str, int] = Field(default_factory=dict)
    generation_modes: dict[str, int] = Field(default_factory=dict)
    guess_prediction_accuracy_percent: float = 0.0
    truth_or_dare_completed_prompts: int = 0
    truth_or_dare_passed_prompts: int = 0


class ActivityTimelineResponse(BaseModel):
    couple_id: UUID
    date_range: DateRangeMeta
    items: list[ActivityItem] = Field(default_factory=list)
    page: int = 1
    page_size: int = 20
    total: int = 0
    total_pages: int = 0
