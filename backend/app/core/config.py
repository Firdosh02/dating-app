from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "TogetherAI"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "development-only-change-me"
    access_token_expire_minutes: int = 30
    database_url: str = "postgresql+asyncpg://togetherai:togetherai@localhost:5432/togetherai"
    redis_url: str = "redis://localhost:6379/0"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    jwt_algorithm: str = "HS256"
    frontend_url: str = "http://localhost:3000"
    cors_origins: str = ""
    livekit_url: str = ""
    livekit_api_key: str = ""
    livekit_api_secret: str = ""
    livekit_webhook_secret: str = ""
    livekit_token_ttl_seconds: int = 900
    call_ring_timeout_seconds: int = 30
    call_reconnect_grace_seconds: int = 30

    model_config = SettingsConfigDict(env_file="../.env", extra="ignore", case_sensitive=False)

    @property
    def cors_allow_origins(self) -> list[str]:
        origins = [self.frontend_url.strip()]
        if self.cors_origins:
            origins.extend(
                origin.strip() for origin in self.cors_origins.split(",") if origin.strip()
            )
        return list(dict.fromkeys(origin for origin in origins if origin))


settings = Settings()
