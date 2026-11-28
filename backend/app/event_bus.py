import asyncio
import logging
from typing import Any

logger = logging.getLogger("jobh.event_bus")


class EventBus:
    """In-memory publish/subscribe event bus for real-time Server-Sent Events (SSE)."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        self._subscribers.add(q)
        logger.debug("Client connected to SSE event bus. Total subscribers: %d", len(self._subscribers))
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(q)
        logger.debug("Client disconnected from SSE event bus. Remaining: %d", len(self._subscribers))

    @property
    def client_count(self) -> int:
        return len(self._subscribers)

    async def publish(self, event: dict[str, Any]) -> None:
        """Publishes an event to all connected subscriber queues, discarding full/dead queues."""
        if not self._subscribers:
            return

        dead_queues: list[asyncio.Queue[dict[str, Any]]] = []
        for q in self._subscribers:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                dead_queues.append(q)

        for q in dead_queues:
            self._subscribers.discard(q)


event_bus = EventBus()
