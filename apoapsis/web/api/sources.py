"""Sources endpoints."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
import os
from fastapi.templating import Jinja2Templates

from apoapsis.database.connection import Database
from apoapsis.database.repositories.source import SourceRepository
from apoapsis.web.dependencies import get_db

PKG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
templates = Jinja2Templates(directory=os.path.join(PKG_ROOT, "templates"))

router = APIRouter(tags=["sources"])

@router.get("/sources", response_class=HTMLResponse)
async def list_sources(request: Request, db: Database = Depends(get_db)):
    with db.session() as conn:
        repo = SourceRepository(conn)
        sources = repo.get_all()

    return templates.TemplateResponse(request, name=
        "sources.html",
        context={"request": request, "sources": sources}
    )

@router.post("/api/sources/{source_id}/toggle", response_class=HTMLResponse)
async def toggle_source(request: Request, source_id: int, db: Database = Depends(get_db)):
    with db.transaction() as conn:
        repo = SourceRepository(conn)
        source = repo.get_by_id(source_id)
        if source:
            repo.toggle_enabled(source_id, not source["enabled"])
            source = repo.get_by_id(source_id)

    return templates.TemplateResponse(request, name=
        "components/source_row.html",
        context={"request": request, "source": source}
    )
