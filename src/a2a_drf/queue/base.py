"""Event queue backends for A2A-DRF."""

from abc import ABC, abstractmethod
from typing import Any, Dict, AsyncIterator, Optional
import json


class EventQueue(ABC):
    """Abstract base class for event queue backends."""

    @abstractmethod
    async def publish(self, channel: str, event: Dict[str, Any]) -> None:
        """Publish event to channel."""
        pass

    @abstractmethod
    async def subscribe(
        self, channel: str, last_id: Optional[str] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to events on channel."""
        pass
