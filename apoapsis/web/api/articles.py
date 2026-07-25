"""Articles endpoints and HTML rendering."""

import os
from typing import Optional
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from apoapsis.database.connection import Database
from apoapsis.database.repositories.article import ArticleRepository
from apoapsis.database.repositories.category import UserCategoryRepository, LlmCategoryRepository
from apoapsis.services.content_service import ContentService
from apoapsis.web.dependencies import get_db

PKG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
templates = Jinja2Templates(directory=os.path.join(PKG_ROOT, "templates"))

# Custom Jinja2 filter
def timeago_filter(dt_str: str) -> str:
    # Just render directly (or implement a simple logic in JS/Alpine). We'll keep it simple: return the datetime string for now, client can format.
    # In a full app, you'd use humanize. For now, 2026-X: return as is.
    if not dt_str: return ""
    return dt_str.split(".")[0][:16]  # "YYYY-MM-DD HH:MM"

templates.env.filters["timeago"] = timeago_filter

router = APIRouter(tags=["articles"])

@router.get("/", response_class=HTMLResponse)
async def index(
    request: Request,
    db: Database = Depends(get_db),
    unread: bool = False,
    bookmarked: bool = False,
    llm_cat: Optional[str] = None,
    user_cat: Optional[int] = None,
    offset: int = 0
):
    with db.session() as conn:
        repo = ArticleRepository(conn)
        articles = repo.get_feed(
            limit=50,
            offset=offset,
            unread_only=unread,
            bookmarked_only=bookmarked,
            llm_category=llm_cat,
            user_category_id=user_cat
        )

        user_cat_repo = UserCategoryRepository(conn)
        user_categories = user_cat_repo.get_all()

    # Note: HTMX pagination can request the same endpoint with an offset and swap 'beforeend'
    if request.headers.get("HX-Request") and offset > 0:
        return templates.TemplateResponse(request, name=
            "components/article_feed.html",
            context={"request": request, "articles": articles, "user_categories": user_categories}
        )

    return templates.TemplateResponse(request, name=
        "index.html",
        context={
            "request": request,
            "articles": articles,
            "user_categories": user_categories,
            "current_unread": unread,
            "current_bookmarked": bookmarked
        }
    )

@router.get("/articles/{article_id}", response_class=HTMLResponse)
async def article_detail(request: Request, article_id: int, db: Database = Depends(get_db)):
    with db.session() as conn:
        repo = ArticleRepository(conn)
        article = repo.find_by_id(article_id)

        user_cat_repo = UserCategoryRepository(conn)
        user_categories = user_cat_repo.get_all()

    return templates.TemplateResponse(request, name=
        "article.html",
        context={"request": request, "article": article, "user_categories": user_categories}
    )

# HTMX partial re-renders

@router.post("/api/articles/{article_id}/read", response_class=HTMLResponse)
async def toggle_read(request: Request, article_id: int, db: Database = Depends(get_db)):
    with db.transaction() as conn:
        repo = ArticleRepository(conn)
        article = repo.find_by_id(article_id)
        if article:
            repo.set_read(article_id, not article["read"])
            article = repo.find_by_id(article_id) # reload

        user_categories = UserCategoryRepository(conn).get_all()

    return templates.TemplateResponse(request, name=
        "components/article_card.html",
        context={"request": request, "article": article, "user_categories": user_categories}
    )

@router.post("/api/articles/{article_id}/bookmark", response_class=HTMLResponse)
async def toggle_bookmark(request: Request, article_id: int, db: Database = Depends(get_db)):
    with db.transaction() as conn:
        repo = ArticleRepository(conn)
        article = repo.find_by_id(article_id)
        if article:
            repo.set_bookmarked(article_id, not article["bookmarked"])
            article = repo.find_by_id(article_id)

        user_categories = UserCategoryRepository(conn).get_all()

    return templates.TemplateResponse(request, name=
        "components/article_card.html",
        context={"request": request, "article": article, "user_categories": user_categories}
    )

@router.patch("/api/articles/{article_id}/category", response_class=HTMLResponse)
async def set_category(request: Request, article_id: int, user_category: Optional[int] = Form(None), db: Database = Depends(get_db)):
    with db.transaction() as conn:
        repo = ArticleRepository(conn)
        repo.set_user_category(article_id, user_category)
        article = repo.find_by_id(article_id)
        user_categories = UserCategoryRepository(conn).get_all()

    # Determine if we swap the full card, or just the badge depending on what sent the request.
    # Usually returning the full card is safest for feed view.
    return templates.TemplateResponse(request, name=
        "components/article_card.html",
        context={"request": request, "article": article, "user_categories": user_categories}
    )

@router.get("/api/articles/{article_id}/content", response_class=HTMLResponse)
async def fetch_content(request: Request, article_id: int, db: Database = Depends(get_db)):
    # Called on demand when the user clicks Investigate
    svc = ContentService(db)
    result = svc.fetch_content(article_id)

    # Return partial HTML the client expects
    if result["status"] == "ok":
        html = f"<div class='content-body'>{result['content']}</div>"
    else:
        html = f"<div class='content-error' style='color:red;'>{result.get('error')}</div>"

    return HTMLResponse(content=html)
