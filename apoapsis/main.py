"""Main entrypoint for Apoapsis."""

import uvicorn
import argparse
import sys
import logging
import os

from apoapsis.config import settings
from apoapsis.cli_feed import run_feed, run_read

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

def _start() -> None:
    print(f"Starting Apoapsis dashboard on http://{settings.host}:{settings.port}")
    # Run uvicorn (which internally kicks off the background async pipeline via lifecycle hooks in app.py)
    # Exclude data folder so sqlite writes don't trigger server restarts when reload is True
    uvicorn.run(
        "apoapsis.web.app:create_app",
        host=settings.host,
        port=settings.port,
        factory=True,
        log_level="info",
        reload=True,
        reload_excludes=["data/*", "*.db", "*.sqlite3"]
    )

def _seed() -> None:
    from apoapsis.database.connection import Database
    from apoapsis.database.migrate import run_migrations
    from apoapsis.database.repositories.source import SourceRepository
    from apoapsis.services.source_service import SourceService

    print("Seeding database...")
    db = Database(settings.db_path)
    with db.transaction() as conn:
        run_migrations(conn)

    with db.transaction() as conn:
        repo = SourceRepository(conn)
        svc = SourceService(repo)
        svc.seed_from_config()
    print("Seeding complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Apoapsis: High Signal, Low Friction Tech News")
    subparsers = parser.add_subparsers(dest="command")

    # Command: start
    start_parser = subparsers.add_parser("start", help="Boot the background ingestion loop and web server")

    # Command: serve (legacy fallback)
    serve_parser = subparsers.add_parser("serve", help="Alias for start")

    # Command: seed
    seed_parser = subparsers.add_parser("seed", help="Seed sources into database")

    # Command: feed
    feed_parser = subparsers.add_parser("feed", help="Pull the latest curated list directly into stdout")
    feed_parser.add_argument("--category", "-c", type=str, help="Filter by LLM category (post, maybe, breaking, etc.)", default=None)
    feed_parser.add_argument("--limit", type=int, help="Number of articles to show", default=20)

    # Command: read
    read_parser = subparsers.add_parser("read", help="Fetch and page an article's raw extracted text in the terminal")
    read_parser.add_argument("id", type=int, help="The numeric ID of the article to read")

    args = parser.parse_args()

    if args.command in ("start", "serve") or not args.command:
        _start()
    elif args.command == "seed":
        _seed()
    elif args.command == "feed":
        run_feed(category=args.category, limit=args.limit)
    elif args.command == "read":
        run_read(article_id=args.id)

if __name__ == "__main__":
    main()
