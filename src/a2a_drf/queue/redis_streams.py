"""Redis Streams queue backend for A2A-DRF."""

from typing import Any, Dict, AsyncIterator, Optional
import json

try:
    import redis.asyncio as redis

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

from a2a_drf.queue.base import EventQueue


class RedisStreamsQueue(EventQueue):
    """Queue using Redis Streams for production deployments."""

    def __init__(self, redis_url: str = "redis://localhost:6379/0", max_stream_length: int = 1000):
        if not REDIS_AVAILABLE:
            raise ImportError("Redis package is required for RedisStreamsQueue")

        self.redis_url = redis_url
        self.max_stream_length = max_stream_length
        self._redis = None

    @property
    async def redis(self):
        """Lazy initialization of Redis connection."""
        if self._redis is None:
            self._redis = redis.from_url(self.redis_url)
        return self._redis

    async def publish(self, channel: str, event: Dict[str, Any]) -> None:
        """Publish event to Redis Stream."""
        r = await self.redis
        await r.xadd(
            channel, {"data": json.dumps(event)}, maxlen=self.max_stream_length, approximate=True
        )

    async def subscribe(
        self, channel: str, last_id: Optional[str] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to events on Redis Stream."""
        r = await self.redis

        if last_id is None:
            last_id = "0"

        while True:
            try:
                # Read from stream with blocking
                messages = await r.xread(
                    {channel: last_id},
                    count=1,
                    block=1000,  # Block for 1 second
                )

                if messages:
                    for stream, msgs in messages:
                        for msg_id, fields in msgs:
                            data = json.loads(fields[b"data"])
                            data["_stream_id"] = msg_id.decode()
                            yield data
                            last_id = msg_id.decode()

                            # Check if this is a terminal event
                            if event_type := data.get("type"):
                                if event_type in ["task.completed", "task.failed", "task.canceled"]:
                                    return

            except Exception as e:
                # Log error and continue
                print(f"Redis subscription error: {e}")
                continue

    async def close(self):
        """Close Redis connection."""
        if self._redis:
            await self._redis.close()
