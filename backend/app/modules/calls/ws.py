import asyncio
import json
import logging
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import WebSocket
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)
_CALL_CHANNEL = "togetherai:call-events"


def _call_envelope(event: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "event": event,
        "payload": payload,
        "timestamp": datetime.now(UTC).isoformat(),
    }


class CallConnectionManager:
    """User-scoped WebSocket hub for call signaling with optional Redis pub/sub fanout.

    Never carries raw audio or LiveKit access tokens.
    """

    def __init__(self) -> None:
        self._connections: dict[UUID, set[WebSocket]] = defaultdict(set)
        self._instance_id = str(uuid4())
        self._redis: Redis | None = None
        self._pubsub = None
        self._listener: asyncio.Task | None = None

    async def start(self) -> None:
        try:
            self._redis = Redis.from_url(
                settings.redis_url, decode_responses=True, socket_connect_timeout=0.25
            )
            await self._redis.ping()
            self._pubsub = self._redis.pubsub()
            await self._pubsub.subscribe(_CALL_CHANNEL)
            self._listener = asyncio.create_task(self._listen())
        except RedisError:
            logger.warning("Redis pub/sub unavailable for calls; call events are process-local")
            await self._close_redis()

    async def stop(self) -> None:
        if self._listener is not None:
            self._listener.cancel()
            try:
                await self._listener
            except asyncio.CancelledError:
                pass
            self._listener = None
        await self._close_redis()

    async def _close_redis(self) -> None:
        if self._pubsub is not None:
            await self._pubsub.aclose()
            self._pubsub = None
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None

    async def _listen(self) -> None:
        if self._pubsub is None:
            return
        try:
            async for message in self._pubsub.listen():
                if message.get("type") != "message":
                    continue
                packet = json.loads(message["data"])
                if packet.get("origin") == self._instance_id:
                    continue
                target_user = UUID(packet["user_id"])
                await self._send_local(target_user, packet["message"])
        except RedisError:
            logger.exception("Redis pub/sub listener stopped for calls")
            self._redis = None
            self._pubsub = None

    async def connect(
        self, user_id: UUID, websocket: WebSocket, subprotocol: str | None = None
    ) -> None:
        await websocket.accept(subprotocol=subprotocol)
        self._connections[user_id].add(websocket)

    def disconnect(self, user_id: UUID, websocket: WebSocket) -> None:
        sockets = self._connections.get(user_id)
        if not sockets:
            return
        sockets.discard(websocket)
        if not sockets:
            self._connections.pop(user_id, None)

    def is_online(self, user_id: UUID) -> bool:
        return bool(self._connections.get(user_id))

    async def _send_local(self, user_id: UUID, message: dict[str, Any]) -> None:
        for websocket in tuple(self._connections.get(user_id, ())):
            try:
                await websocket.send_json(message)
            except Exception:
                logger.warning("Failed sending call event to user %s", user_id, exc_info=True)
                self.disconnect(user_id, websocket)

    async def emit_to_user(
        self, user_id: UUID, event: str, payload: dict[str, Any]
    ) -> None:
        message = _call_envelope(event, payload)
        await self._send_local(user_id, message)
        if self._redis is not None:
            try:
                await self._redis.publish(
                    _CALL_CHANNEL,
                    json.dumps(
                        {
                            "origin": self._instance_id,
                            "user_id": str(user_id),
                            "message": message,
                        }
                    ),
                )
            except RedisError:
                logger.exception("Could not publish call event through Redis")

    async def emit_to_users(
        self, user_ids: list[UUID], event: str, payload: dict[str, Any]
    ) -> None:
        for uid in dict.fromkeys(user_ids):
            await self.emit_to_user(uid, event, payload)


call_ws_manager = CallConnectionManager()
