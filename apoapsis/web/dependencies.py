"""FastAPI dependencies."""

from fastapi import Request
from apoapsis.database.connection import Database
from apoapsis.pipeline.event_bus import EventBus
from apoapsis.pipeline.async_pipeline import AsyncPipeline

def get_db(request: Request) -> Database:
    """Dependency: returns the singleton Database instance."""
    # Assuming we attach it to app.state
    return request.app.state.db

def get_bus(request: Request) -> EventBus:
    """Dependency: returns the singleton EventBus instance."""
    return request.app.state.bus
