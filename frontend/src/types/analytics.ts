export type AnalyticsPeriod = "7d" | "30d" | "90d" | "all";

export type DateRangeMeta = {
  period: AnalyticsPeriod | null;
  start_date: string | null;
  end_date: string | null;
};

export type AnalyticsQueryParams = {
  period?: AnalyticsPeriod;
  start_date?: string;
  end_date?: string;
  page?: number;
  page_size?: number;
};

export type AnalyticsOverviewResponse = {
  couple_id: string;
  date_range: DateRangeMeta;
  total_games_generated: number;
  total_games_started: number;
  total_games_completed: number;
  total_questions_answered: number;
  total_sessions_abandoned: number;
  average_game_duration_seconds: number | null;
  game_completion_rate: number;
};

export type EngagementTrendPoint = {
  date: string;
  games_started: number;
  games_completed: number;
  games_abandoned: number;
  questions_answered: number;
};

export type CategoryCount = {
  category: string;
  count: number;
  percentage: number;
};

export type ActivityItem = {
  id: string;
  event_type: string;
  created_at: string;
  game_id: string | null;
  game_title: string | null;
  game_category: string | null;
  session_id: string | null;
  description: string;
  partner_name: string | null;
  user_id: string | null;
};

export type CoupleAnalyticsResponse = {
  couple_id: string;
  couple_name: string;
  date_range: DateRangeMeta;
  total_games_played_together: number;
  total_questions_answered_together: number;
  most_played_categories: CategoryCount[];
  engagement_trends: EngagementTrendPoint[];
  recent_shared_activity: ActivityItem[];
};

export type GameCategoryBreakdown = {
  category: string;
  games_generated: number;
  games_started: number;
  games_completed: number;
  games_abandoned: number;
  completion_rate: number;
  average_duration_seconds: number | null;
  share_percentage: number;
};

export type GameParticipationStats = {
  total_sessions: number;
  two_partner_sessions: number;
  solo_sessions: number;
  participation_rate: number;
};

export type GameAnalyticsResponse = {
  couple_id: string;
  date_range: DateRangeMeta;
  generated_count: number;
  started_count: number;
  completed_count: number;
  abandoned_count: number;
  average_session_duration_seconds: number | null;
  completion_rate: number;
  categories: GameCategoryBreakdown[];
  participation: GameParticipationStats;
  games_by_type: Record<string, number>;
  generation_modes: Record<string, number>;
  guess_prediction_accuracy_percent: number;
  truth_or_dare_completed_prompts: number;
  truth_or_dare_passed_prompts: number;
};

export type ActivityTimelineResponse = {
  couple_id: string;
  date_range: DateRangeMeta;
  items: ActivityItem[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
};
