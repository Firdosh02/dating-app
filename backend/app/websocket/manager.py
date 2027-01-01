import asyncio
import json
import logging
from collections import defaultdict
from uuid import UUID, uuid4

from fastapi import WebSocket
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings
from app.websocket.events import envelope

logger = logging.getLogger(__name__)
_CHANNEL = "togetherai:session-events"


class ConnectionManager:
    """Tracks local sockets and relays broadcasts through Redis when available."""

    def __init__(self) -> None:
        self._connections: dict[UUID, dict[UUID, set[WebSocket]]] = defaultdict(
            lambda: defaultdict(set)
        )
        self._disconnected_users: dict[UUID, set[UUID]] = defaultdict(set)
        self._instance_id = str(uuid4())
        self._redis: Redis | None = None
        self._pubsub = None
        self._listener: asyncio.Task | None = None

    async def start(self) -> None:
        """Enable best-effort cross-instance fanout; PostgreSQL remains authoritative."""
        try:
            self._redis = Redis.from_url(
                settings.redis_url, decode_responses=True, socket_connect_timeout=0.25
            )
            await self._redis.ping()
            self._pubsub = self._redis.pubsub()
            await self._pubsub.subscribe(_CHANNEL)
            self._listener = asyncio.create_task(self._listen())
        except RedisError:
            logger.warning("Redis pub/sub unavailable; WebSocket broadcasts are process-local")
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
                body = packet["message"]
                await self._send_local(
                    UUID(body["session_id"]),
                    body["event"],
                    body.get("payload", {}),
                    UUID(packet["exclude_user"]) if packet.get("exclude_user") else None,
                )
        except RedisError:
            logger.exception("Redis pub/sub listener stopped; broadcasts are process-local")
            self._redis = None
            self._pubsub = None

    async def connect(
        self,
        session_id: UUID,
        user_id: UUID,
        websocket: WebSocket,
        subprotocol: str | None = None,
    ) -> tuple[bool, bool]:
        await websocket.accept(subprotocol=subprotocol)
        sockets = self._connections[session_id][user_id]
        already_connected = bool(sockets)
        reconnected = user_id in self._disconnected_users[session_id]
        self._disconnected_users[session_id].discard(user_id)
        sockets.add(websocket)
        return not already_connected, reconnected

    def disconnect(self, session_id: UUID, user_id: UUID, websocket: WebSocket) -> bool:
        users = self._connections.get(session_id)
        if users is None:
            return False
        sockets = users.get(user_id)
        if sockets is None:
            return False
        sockets.discard(websocket)
        if sockets:
            return False
        users.pop(user_id, None)
        self._disconnected_users[session_id].add(user_id)
        if not users:
            self._connections.pop(session_id, None)
            self._disconnected_users.pop(session_id, None)
        return True

    def is_connected(self, session_id: UUID, user_id: UUID) -> bool:
        return bool(self._connections.get(session_id, {}).get(user_id))

    async def _send_local(
        self, session_id: UUID, event: str, payload=None, exclude: UUID | None = None
    ) -> None:
        message = envelope(event, session_id, payload)
        users = self._connections.get(session_id, {})
        for user_id, sockets in tuple(users.items()):
            if user_id == exclude:
                continue
            for websocket in tuple(sockets):
                await websocket.send_json(message)

    async def send_user(self, session_id: UUID, user_id: UUID, event: str, payload=None) -> None:
        message = envelope(event, session_id, payload)
        for websocket in tuple(self._connections.get(session_id, {}).get(user_id, ())):
            await websocket.send_json(message)

    async def broadcast(
        self, session_id: UUID, event: str, payload=None, exclude: UUID | None = None
    ) -> None:
        message = envelope(event, session_id, payload)
        users = self._connections.get(session_id, {})
        for user_id, sockets in tuple(users.items()):
            if user_id == exclude:
                continue
            for websocket in tuple(sockets):
                await websocket.send_json(message)
        if self._redis is not None:
            try:
                await self._redis.publish(
                    _CHANNEL,
                    json.dumps(
                        {
                            "origin": self._instance_id,
                            "message": message,
                            "exclude_user": str(exclude) if exclude else None,
                        }
                    ),
                )
            except RedisError:
                logger.exception("Could not publish WebSocket event through Redis")

    def connected_users(self, session_id: UUID) -> set[UUID]:
        return set(self._connections.get(session_id, {}))


manager = ConnectionManager()
