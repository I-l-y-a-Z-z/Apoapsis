import re
"""Articles endpoints and HTML rendering."""

import os
from typing import Optional
from fastapi import APIRouter, Depends, Request, Form
import requests
from fastapi.responses import HTMLResponse, Response

from fastapi.templating import Jinja2Templates

from apoapsis.database.connection import Database
from apoapsis.database.repositories.article import ArticleRepository
from apoapsis.database.repositories.category import UserCategoryRepository, LlmCategoryRepository
from apoapsis.database.repositories.daily_report import DailyReportRepository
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
    search: Optional[str] = None,
    limit: int = 50
):
    with db.session() as conn:
        repo = ArticleRepository(conn)
        articles = repo.get_feed(
            limit=limit,
            offset=0,
            unread_only=unread,
            bookmarked_only=bookmarked,
            llm_category=llm_cat,
            user_category_id=user_cat,
            search=search
        )

        user_cat_repo = UserCategoryRepository(conn)
        user_categories = user_cat_repo.get_all()

    # Note: For simple re-renders if the form is submitted via HTMX
    if request.headers.get("HX-Request"):
        return templates.TemplateResponse(request, name=
            "components/article_feed.html",
            context={"request": request, "articles": articles, "user_categories": user_categories}
        )

    import time
    worker = request.app.state.worker
    now = time.time()
    remaining = int(worker.next_run_timestamp - now) if worker else 300
    if remaining < 0: remaining = 300

    return templates.TemplateResponse(request, name=
        "index.html",
        context={
            "request": request,
            "articles": articles,
            "user_categories": user_categories,
            "current_unread": unread,
            "current_bookmarked": bookmarked,
            "current_llm_cat": llm_cat,
            "current_limit": limit,
            "current_search": search,
            "next_update_seconds": remaining
        }
    )

@router.get("/report", response_class=HTMLResponse)
async def report_page(request: Request, db: Database = Depends(get_db)):
    with db.session() as conn:
        repo = DailyReportRepository(conn)
        report = repo.get_today()

    import time
    worker = request.app.state.worker
    now = time.time()
    remaining = int(worker.next_run_timestamp - now) if worker else 300
    if remaining < 0: remaining = 300

    return templates.TemplateResponse(request, name=
        "report.html",
        context={
            "request": request,
            "report": report,
            "next_update_seconds": remaining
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
    repo = ArticleRepository(db.get_connection())
    article = repo.find_by_id(article_id)
    
    svc = ContentService(db)
    result = svc.fetch_content(article_id)

    if result["status"] == "ok":
        import html
        content = html.escape(result['content'])
        html_out = f'''
        <div style="font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;">
            <p style="color: #a1a1aa; font-size: 0.85rem; margin-bottom: 2rem; border-bottom: 1px dashed #27272a; padding-bottom: 1rem;">
                Target: {article['url']}<br>
                Source: {article['source']}
            </p>
            <div style="white-space: pre-wrap; font-size: 0.95rem; line-height: 1.6; color: #f4f4f5;">{content}</div>
        </div>
        '''
    else:
        html_out = f"<div class='content-error' style='color:#f87171;'>[SYS] extraction failed: {result.get('error')}</div>"

    return HTMLResponse(content=html_out)



@router.get("/api/articles/{article_id}/proxy", response_class=HTMLResponse)
async def proxy_article(request: Request, article_id: int, db: Database = Depends(get_db)):
    repo = ArticleRepository(db.get_connection())
    article = repo.find_by_id(article_id)
    if not article or not article["url"]:
        return HTMLResponse("Article URL not found", status_code=404)
        
    url = article["url"]
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0"
    }
    
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        
        # If we get a 403 Forbidden or 401, Medium's WAF caught us. Fallback to Trafilatura!
        if resp.status_code in (401, 403, 429):
            svc = ContentService(db)
            result = svc.fetch_content(article_id)
            if result["status"] == "ok":
                content = result['content']
                html = f"""<div style="font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; padding:2rem; background: #09090b; color: #f4f4f5; min-height: 100vh;">
                    <p style="color: #f59e0b; font-size: 0.85rem; margin-bottom: 2rem; border-bottom: 1px dashed #27272a; padding-bottom: 1rem;">
                        [SYS] Proxy blocked by site (HTTP {resp.status_code}). Falling back to text extraction.<br>
                        Target: {url}
                    </p>
                    <div style="white-space: pre-wrap; font-size: 0.95rem; line-height: 1.6; color: #f4f4f5;">{content}</div>
                </div>"""
                return HTMLResponse(content=html, status_code=200)

        # Fix encoding
        resp.encoding = resp.apparent_encoding or "utf-8"
        content = resp.text

        # Some sites (like Medium) crash inside our proxy due to client-side JS routing issues.
        # So we strip scripts just for them, while letting SPA sites like Product Hunt keep them.
        import urllib.parse
        parsed = urllib.parse.urlparse(url)
        domain = parsed.netloc.lower()
        
        strip_scripts_for = ["medium.com", "towardsdatascience.com", "uxdesign.cc", "levelup.gitconnected.com", "betterprogramming.pub", "coinbase.com"]
        
        if any(d in domain for d in strip_scripts_for):
            content = re.sub(r'<script[^>]*>.*?</script>', '', content, flags=re.DOTALL | re.IGNORECASE)
        
        # Inject <base href="..."> so that relative CSS, JS, and images load correctly
        base_tag = f'<base href="{url}">'
        if "<head>" in content.lower():
            content = re.sub(r'(<head[^>]*>)', r'\1\n    ' + base_tag, content, count=1, flags=re.IGNORECASE)
        else:
            content = f"<head>{base_tag}</head>\n" + content
            
        return HTMLResponse(content=content, status_code=resp.status_code)
    except Exception as e:
        return HTMLResponse(f"Failed to load: {str(e)}", status_code=500)
