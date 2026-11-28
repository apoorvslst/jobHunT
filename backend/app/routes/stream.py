import asyncio
from datetime import datetime, timezone
import json
import logging
from collections.abc import AsyncGenerator
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.event_bus import event_bus

logger = logging.getLogger("jobh.routes.stream")
router = APIRouter(prefix="/api/stream", tags=["stream"])


async def event_generator() -> AsyncGenerator[str, None]:
    q = event_bus.subscribe()
    try:
        # Initial greeting event
        yield f"event: connected\ndata: {json.dumps({'status': 'live', 'time': datetime.now(timezone.utc).isoformat()})}\n\n"

        while True:
            try:
                # Wait for up to 20 seconds for new events from poller
                event_data = await asyncio.wait_for(q.get(), timeout=20.0)
                event_type = event_data.get("type", "message")
                yield f"event: {event_type}\ndata: {json.dumps(event_data)}\n\n"
            except asyncio.TimeoutError:
                # Send periodic heartbeat to keep the SSE connection alive
                yield f"event: heartbeat\ndata: {json.dumps({'ts': datetime.now(timezone.utc).isoformat()})}\n\n"
    except asyncio.CancelledError:
        pass
    finally:
        event_bus.unsubscribe(q)


@router.get("")
async def stream_jobs():
    """Server-Sent Events endpoint streaming new jobs in real-time."""
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
