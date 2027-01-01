import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    return bool(settings.livekit_url and settings.livekit_api_key and settings.livekit_api_secret)


def require_livekit_config() -> tuple[str, str, str]:
    if not is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LiveKit voice calling is not configured on the server",
        )
    return settings.livekit_url, settings.livekit_api_key, settings.livekit_api_secret


def generate_participant_token(
    *,
    room_name: str,
    user_id: UUID,
    display_name: str,
    ttl_seconds: int | None = None,
) -> tuple[str, datetime, str]:
    """Generate a short-lived LiveKit audio-only JWT for one authorized participant."""
    url, api_key, api_secret = require_livekit_config()
    ttl = ttl_seconds or settings.livekit_token_ttl_seconds
    expires_at = datetime.now(UTC) + timedelta(seconds=ttl)

    from livekit.api import AccessToken, VideoGrants

    grants = VideoGrants(
        room_join=True,
        room=room_name,
        can_publish=True,
        can_subscribe=True,
        can_publish_data=False,
        room_admin=False,
        room_create=False,
        room_list=False,
        room_record=False,
    )
    token = (
        AccessToken(api_key, api_secret)
        .with_identity(str(user_id))
        .with_name(display_name)
        .with_ttl(timedelta(seconds=ttl))
        .with_grants(grants)
        .to_jwt()
    )
    return token, expires_at, url


async def delete_room(room_name: str) -> None:
    """Best-effort cleanup of a LiveKit room when a call terminates."""
    if not is_configured():
        return
    from livekit.api import DeleteRoomRequest, LiveKitAPI

    lk_api = LiveKitAPI(
        url=settings.livekit_url,
        api_key=settings.livekit_api_key,
        api_secret=settings.livekit_api_secret,
    )
    try:
        await lk_api.room.delete_room(DeleteRoomRequest(room=room_name))
    except Exception:
        logger.warning("Could not delete LiveKit room %s", room_name, exc_info=True)
    finally:
        await lk_api.aclose()


def verify_webhook(raw_body: str, auth_header: str) -> dict[str, Any]:
    """Verify a LiveKit webhook signature using the official SDK."""
    secret = settings.livekit_webhook_secret or settings.livekit_api_secret
    api_key = settings.livekit_api_key
    if not api_key or not secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LiveKit webhook verification is not configured",
        )
    if not auth_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing LiveKit webhook authorization header",
        )

    from livekit.api import TokenVerifier, WebhookReceiver

    verifier = TokenVerifier(api_key=api_key, api_secret=secret)
    receiver = WebhookReceiver(token_verifier=verifier)
    try:
        event = receiver.receive(raw_body, auth_header)
    except Exception as exc:
        logger.warning("Rejected invalid LiveKit webhook signature (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid LiveKit webhook signature",
        ) from exc

    room_name = getattr(getattr(event, "room", None), "name", None) or None
    participant_identity = getattr(getattr(event, "participant", None), "identity", None) or None
    return {
        "event_id": getattr(event, "id", "") or "",
        "event": getattr(event, "event", "") or "",
        "room_name": room_name,
        "participant_identity": participant_identity,
    }
