import asyncio
from collections.abc import AsyncIterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.dependencies import get_session
from app.db.base import Base
from app.main import app
from app.modules.interests.models import Interest


@pytest.fixture(autouse=True)
def disable_openai_for_tests(monkeypatch) -> None:
    """Never let an automated test make a paid provider request."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "openai_api_key", "")


@pytest.fixture
def client(tmp_path):
    database_path = tmp_path / "togetherai-test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{database_path}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def initialize() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all(
                Interest(slug=slug, name=name)
                for slug, name in [
                    ("travel", "Travel"),
                    ("food", "Food"),
                    ("movies", "Movies"),
                    ("music", "Music"),
                    ("adventure", "Adventure"),
                    ("photography", "Photography"),
                    ("sports", "Sports"),
                ]
            )
            await session.commit()

    asyncio.run(initialize())

    async def override_session() -> AsyncIterator:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())
