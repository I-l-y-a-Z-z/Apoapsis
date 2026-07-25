"""Events SSE endpoint."""

import json
import asyncio
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from apoapsis.pipeline.event_bus import EventBus
from apoapsis.web.dependencies import get_bus

router = APIRouter(prefix="/api/events", tags=["events"])

@router.get("")
async def event_stream(bus: EventBus = Depends(get_bus)):
    queue = await bus.subscribe()

    async def generate():
        try:
            # Send initial heartbeat to confirm connection
            yield f"event: connected\ndata: {json.dumps({'status': 'ok'})}\n\n"
            while True:
                event = await queue.get()
                yield f"event: {event['event']}\ndata: {json.dumps(event['data'])}\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            bus.unsubscribe(queue)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # nginx compatibility
        }
    )
