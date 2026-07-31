"""Events SSE endpoint."""

import json
import asyncio
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from fastapi.templating import Jinja2Templates

from apoapsis.pipeline.event_bus import EventBus
from apoapsis.web.dependencies import get_bus
from apoapsis.database.connection import Database
from apoapsis.web.dependencies import get_db
from apoapsis.database.repositories.category import UserCategoryRepository

import os
import time

PKG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
templates = Jinja2Templates(directory=os.path.join(PKG_ROOT, "templates"))

# Keep same filters as articles.py to avoid missing filter issues
def timeago_filter(dt_str: str) -> str:
    if not dt_str: return ""
    return str(dt_str).split(".")[0][:16]
templates.env.filters["timeago"] = timeago_filter

router = APIRouter(prefix="/api/events", tags=["events"])

@router.get("")
async def event_stream(request: Request, bus: EventBus = Depends(get_bus), db: Database = Depends(get_db)):
    queue = await bus.subscribe()

    async def generate():
        try:
            # Send initial heartbeat to confirm connection
            yield f"event: connected\ndata: {json.dumps({'status': 'ok'})}\n\n"
            while True:
                event = await queue.get()
                if event['event'] in ('new_article', 'update_article'):
                    # We need to render the article_card.html HTMX fragment and send that as data
                    with db.session() as conn:
                        user_categories = UserCategoryRepository(conn).get_all()

                    html_content = templates.get_template("components/article_card.html").render(
                        request=request,
                        article=event['data'],
                        user_categories=user_categories
                    )

                    if event['event'] == 'update_article':
                        # Make this an Out-of-Band swap so it replaces the existing element by ID
                        html_content = html_content.replace('<article class="article-card"', '<article class="article-card" hx-swap-oob="outerHTML"') # Fallback if no ID just in case
                        html_content = html_content.replace('<article class="article-card" id="', '<article class="article-card" hx-swap-oob="outerHTML" id="')

                    # Canonical SSE formatting: prepend 'data: ' to every physical newline
                    data_payload = '\n'.join([f"data: {line}" for line in html_content.split('\n')])

                    yield f"event: {event['event']}\n{data_payload}\n\n"
                elif event['event'] == 'cycle_complete':
                    worker = request.app.state.worker
                    now = time.time()
                    remaining = int(worker.next_run_timestamp - now) if worker else 300
                    if remaining < 0: remaining = 300
                    event['data'] = {"remaining_seconds": remaining}
                    yield f"event: {event['event']}\ndata: {json.dumps(event['data'])}\n\n"
                else:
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

@router.get("/trigger")
async def trigger_cycle(request: Request):
    bus = request.app.state.bus
    await request.app.state.worker.service.bus.subscribe() # just trick to test
    # Better: just set the interval to 1s? No, just publish a fake event.
    bus.publish({
        "event": "new_article",
        "data": {
            "id": 9999,
            "title": "FAKE TITLE",
            "url": "http://fake",
            "source": "FAKE",
            "score": 0,
            "source_type": "rss",
            "first_seen_at": "2026-07-27 12:00:00",
            "read": 0,
            "bookmarked": 0,
            "llm_category": "post",
            "llm_summary": "Summary"
        }
    })
    return {"status": "triggered"}
