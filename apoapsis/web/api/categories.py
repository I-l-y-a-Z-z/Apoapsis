"""Categories endpoints."""

from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse
import os
from fastapi.templating import Jinja2Templates

from apoapsis.database.connection import Database
from apoapsis.database.repositories.category import UserCategoryRepository
from apoapsis.web.dependencies import get_db

PKG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
templates = Jinja2Templates(directory=os.path.join(PKG_ROOT, "templates"))

router = APIRouter(tags=["categories"])

@router.get("/categories", response_class=HTMLResponse)
async def list_categories(request: Request, db: Database = Depends(get_db)):
    with db.session() as conn:
        repo = UserCategoryRepository(conn)
        categories = repo.get_all()

    return templates.TemplateResponse(request, name=
        "categories.html",
        context={"request": request, "categories": categories}
    )
