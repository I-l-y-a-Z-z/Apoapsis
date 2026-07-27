import sqlite3
import sys
import pydoc
from datetime import datetime

from apoapsis.config import settings
from apoapsis.database.connection import Database
from apoapsis.database.repositories.article import ArticleRepository

def run_feed(category=None, limit=20):
    db = Database(settings.db_path)
    
    # ANSI escape codes
    BOLD = '\033[1m'
    DIM = '\033[2m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BLUE = '\033[94m'
    RESET = '\033[0m'
    
    cat_colors = {
        'post': GREEN,
        'maybe': YELLOW,
        'breaking': RED,
        'ignore': DIM
    }
    
    with db.session() as conn:
        repo = ArticleRepository(conn)
        filters = {}
        if category and category != 'all':
            filters['llm_category'] = category.lower()
        articles = repo.get_feed(limit=limit, **filters)
    
    print(f"\n{BOLD}apoapsis v0.2.0 {DIM}──{RESET} {BOLD}Curated Feed{RESET} (Category: {category.upper() if category else 'ALL'})")
    print(f"{DIM}=" * 60 + f"{RESET}\n")
    
    if not articles:
        print(f" {DIM}No articles found.{RESET}\n")
        return
        
    for a in articles:
        # e.g. 2026-07-26 12:34:56.123456 -> 12:34
        try:
            dt = datetime.strptime(a['first_seen_at'].split('.')[0], "%Y-%m-%d %H:%M:%S")
            time_str = dt.strftime("%H:%M")
        except:
            time_str = a['first_seen_at'][:16]
            
        color = cat_colors.get(a['llm_category'], DIM)
        cat_str = (a['llm_category'] or 'none').upper()
        
        # ID badge
        id_str = f"[{a['id']:<4}]"
        
        print(f"{color}{id_str}{RESET} {BOLD}[{a['source']}]{RESET}  {DIM}({time_str}){RESET}  {color}● {cat_str}{RESET}")
        print(f" ❯ {a['title']}")
        print(f"   {DIM}{a['url']}{RESET}\n")


def run_read(article_id: int):
    from apoapsis.services.content_service import ContentService
    
    db = Database(settings.db_path)
    with db.session() as conn:
        repo = ArticleRepository(conn)
        article = repo.find_by_id(article_id)
    
    if not article:
        print(f"Article {article_id} not found.")
        sys.exit(1)
        
    svc = ContentService(db)
    result = svc.fetch_content(article_id)
    
    if result["status"] == "ok":
        content = result["content"]
        # Format the text using a pager like `less`
        header = f"=== {article['title']} ===\nSource: {article['source']} | URL: {article['url']}\n{'-'*80}\n\n"
        # We use pydoc.pager which automatically uses `less` natively in python
        pydoc.pager(header + content)
    else:
        print(f"Error fetching content: {result.get('error')}")
        sys.exit(1)
