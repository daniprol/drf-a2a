"""Redis Streams event queue backend for A2A-DRF.

This module provides a Redis Streams-based event queue with optional
persistence for event replay support.
"""

from typing import Any, Dict, AsyncIterator, Optional
import json
import asyncio
from datetime import datetime
import logging

from a2a.types import TaskStatusUpdateEvent, TaskArtifactUpdateEvent
from a2a_drf.queue.base import StoredEventQueue

try:
    import redis.asyncio as aioredis

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    aioredis = None  # type: ignore

logger = logging.getLogger(__name__)


class RedisEventQueue(StoredEventQueue):
    """Redis Streams-based event queue with storage support.

    This queue uses Redis Streams for real-time event distribution and
    optionally persists events for replay capability.

    Features:
    - Real-time event publishing via Redis Streams
    - Optional event persistence for replay
    - Automatic stream trimming to prevent unbounded growth
    - Support for consumer groups (future enhancement)

    Example:
        ```python
        import redis.asyncio as aioredis
        from a2a_drf.queue.redis_streams import RedisEventQueue
        from a2a_drf.storage.in_memory import InMemoryEventStorage

        redis_client = aioredis.Redis()
        storage = InMemoryEventStorage()

        queue = RedisEventQueue(
            redis_client=redis_client,
            event_storage=storage,  # Optional - enables replay
            stream_prefix="a2a:events",
            max_stream_length=10000
        )
        ```
    """

    def __init__(
        self,
        redis_client=None,
        event_storage=None,
        stream_prefix: str = "a2a:events",
        max_stream_length: int = 10000,
        block_timeout_ms: int = 1000,
    ):
        """Initialize Redis Streams event queue.

        Args:
            redis_client: Redis client instance (aioredis.Redis).
                         Must be provided if REDIS_URL is not set.
            event_storage: Optional EventStorage for replay support.
            stream_prefix: Prefix for Redis stream keys.
            max_stream_length: Maximum entries per stream (approximate).
            block_timeout_ms: Timeout for blocking reads in milliseconds.

        Raises:
            ImportError: If redis package is not installed.
            ValueError: If redis_client is not provided.
        """
        if not REDIS_AVAILABLE:
            raise ImportError(
                "Redis package is required for RedisEventQueue. "
                "Install with: pip install a2a-drf[redis]"
            )

        super().__init__(event_storage)

        if redis_client is None:
            raise ValueError(
                "redis_client is required. Create one with: "
                "aioredis.Redis.from_url('redis://localhost:6379')"
            )

        self.redis = redis_client
        self.stream_prefix = stream_prefix
        self.max_stream_length = max_stream_length
        self.block_timeout_ms = block_timeout_ms

        self._subscribers: Dict[str, asyncio.Queue] = {}
        self._running = False
        self._reader_task: Optional[asyncio.Task] = None

    def _get_stream_key(self, task_id: str) -> str:
        """Get the Redis stream key for a task."""
        return f"{self.stream_prefix}:{task_id}"

    async def _publish_to_subscribers(self, task_id: str, event_data: Dict[str, Any]) -> None:
        """Publish event to Redis Stream and local subscribers."""
        stream_key = self._get_stream_key(task_id)

        try:
            # Add to Redis Stream with approximate max length
            event_json = json.dumps(event_data, default=str)
            await self.redis.xadd(
                stream_key, {"data": event_json}, maxlen=self.max_stream_length, approximate=True
            )

            # Also notify local subscribers for lower latency
            if task_id in self._subscribers:
                try:
                    await self._subscribers[task_id].put(event_data)
                except Exception as e:
                    logger.debug(f"Failed to notify local subscriber: {e}")

        except Exception as e:
            logger.error(f"Failed to publish to Redis: {e}")
            raise

    async def _subscribe_live(self, task_id: str) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to live events from Redis Stream."""
        stream_key = self._get_stream_key(task_id)

        # Create local queue for this subscriber
        queue = asyncio.Queue()
        self._subscribers[task_id] = queue

        # Start the background reader if not running
        if not self._running:
            self._running = True
            self._reader_task = asyncio.create_task(self._stream_reader())

        try:
            while self._running:
                try:
                    # Wait for events with timeout
                    event = await asyncio.wait_for(queue.get(), timeout=5.0)
                    yield event
                except asyncio.TimeoutError:
                    continue
                except Exception as e:
                    logger.error(f"Error receiving event: {e}")
                    break
        finally:
            # Cleanup
            if task_id in self._subscribers:
                del self._subscribers[task_id]

    async def _stream_reader(self) -> None:
        """Background task to read from Redis Streams."""
        # This is a simplified implementation
        # In production, you might want to use XREAD with multiple streams
        while self._running:
            try:
                # Check all subscribed streams
                if self._subscribers:
                    streams = {
                        self._get_stream_key(task_id): "$" for task_id in self._subscribers.keys()
                    }

                    messages = await self.redis.xread(
                        streams=streams, block=self.block_timeout_ms, count=100
                    )

                    for stream_name, events in messages:
                        task_id = stream_name.decode().replace(f"{self.stream_prefix}:", "")

                        if task_id in self._subscribers:
                            for msg_id, fields in events:
                                try:
                                    data = json.loads(fields[b"data"])
                                    data["_redis_id"] = msg_id.decode()
                                    await self._subscribers[task_id].put(data)
                                except Exception as e:
                                    logger.error(f"Error processing message: {e}")
                else:
                    await asyncio.sleep(0.1)

            except Exception as e:
                logger.error(f"Stream reader error: {e}")
                await asyncio.sleep(1)

    async def get_events_since(
        self, task_id: str, after_event_id: str, limit: int = 1000
    ) -> AsyncIterator[Dict[str, Any]]:
        """Get events from Redis Stream since a specific ID."""
        stream_key = self._get_stream_key(task_id)

        try:
            # Read from stream starting after the given ID
            messages = await self.redis.xrange(
                stream_key,
                min=f"({after_event_id}",  # Exclusive
                max="+",
                count=limit,
            )

            for msg_id, fields in messages:
                try:
                    data = json.loads(fields[b"data"])
                    data["_redis_id"] = msg_id.decode()
                    yield data
                except Exception as e:
                    logger.error(f"Error decoding message: {e}")

        except Exception as e:
            logger.error(f"Error reading from Redis: {e}")

        # Continue with live events
        async for event in self._subscribe_live(task_id):
            yield event

    async def close(self) -> None:
        """Close the queue and cleanup."""
        self._running = False

        if self._reader_task:
            self._reader_task.cancel()
            try:
                await self._reader_task
            except asyncio.CancelledError:
                pass

        self._subscribers.clear()

        # Close Redis connection if we created it
        # (Don't close if passed from outside)

    async def cleanup_task_streams(self, task_id: str) -> int:
        """Delete all streams for a task.

        Args:
            task_id: The task ID to cleanup.

        Returns:
            Number of streams deleted (0 or 1).
        """
        stream_key = self._get_stream_key(task_id)
        deleted = await self.redis.delete(stream_key)
        return deleted

    async def get_stream_info(self, task_id: str) -> Dict[str, Any]:
        """Get information about a task's stream.

        Args:
            task_id: The task ID.

        Returns:
            Dict with stream information (length, first/last ID, etc.).
        """
        stream_key = self._get_stream_key(task_id)

        try:
            info = await self.redis.xinfo_stream(stream_key)
            return {
                "length": info.get(b"length", 0),
                "radix_tree_keys": info.get(b"radix-tree-keys", 0),
                "radix_tree_nodes": info.get(b"radix-tree-nodes", 0),
                "last_generated_id": info.get(b"last-generated-id", b"").decode(),
                "first_entry": info.get(b"first-entry"),
                "last_entry": info.get(b"last-entry"),
            }
        except Exception as e:
            logger.error(f"Error getting stream info: {e}")
            return {"error": str(e)}
