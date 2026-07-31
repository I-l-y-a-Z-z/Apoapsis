"""FastAPI Application factory."""

import logging
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from apoapsis.config import settings
from apoapsis.database.connection import Database
from apoapsis.database.migrate import run_migrations
from apoapsis.pipeline.event_bus import EventBus
from apoapsis.pipeline.async_pipeline import AsyncPipeline
from apoapsis.services.pipeline_service import PipelineService

# Routers
from .api.articles import router as articles_router
from .api.events import router as events_router
from .api.sources import router as sources_router
from .api.categories import router as categories_router
from .api.reports import router as reports_router

try:
    # Need to load early for absolute paths if running from module root
    from apoapsis.web.dependencies import get_db
except ImportError:
    pass

logger = logging.getLogger(__name__)

def create_app() -> FastAPI:
    app = FastAPI(title="Apoapsis", description="Tech News Aggregator Dashboard", version="0.2.0")

    # DB & Bus
    db = Database(settings.db_path)
    bus = EventBus()

    app.state.db = db
    app.state.bus = bus

    # Pipeline worker
    service = PipelineService(db, bus)
    worker = AsyncPipeline(service, interval=settings.poll_interval)
    app.state.worker = worker

    @app.on_event("startup")
    async def startup_event():
        logger.info("Initializing database...")
        with db.transaction() as conn:
            run_migrations(conn)

        logger.info("Starting pipeline worker thread...")
        worker.start()

    @app.on_event("shutdown")
    async def shutdown_event():
        logger.info("Stopping pipeline worker thread...")
        worker.stop()

    import os
    PKG_ROOT = os.path.dirname(os.path.abspath(__file__))

    # Static files
    app.mount("/static", StaticFiles(directory=os.path.join(PKG_ROOT, "static")), name="static")

    # Routers
    app.include_router(articles_router)
    app.include_router(events_router)
    app.include_router(sources_router)
    app.include_router(categories_router)
    app.include_router(reports_router)

    return app
