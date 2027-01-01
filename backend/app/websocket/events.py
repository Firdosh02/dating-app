from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.modules.sessions.schemas import ServerEvent


def envelope(event: str, session_id: UUID, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    return ServerEvent(
        event=event,
        session_id=session_id,
        payload=payload or {},
        timestamp=datetime.now(UTC),
    ).model_dump(mode="json")
