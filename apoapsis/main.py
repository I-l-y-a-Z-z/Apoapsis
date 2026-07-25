"""Main entrypoint for Apoapsis."""

import uvicorn
import argparse
import sys
import logging

from apoapsis.config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

def _serve() -> None:
    print(f"Starting Apoapsis dashboard on http://{settings.host}:{settings.port}")
    uvicorn.run(
        "apoapsis.web.app:create_app",
        host=settings.host,
        port=settings.port,
        factory=True,
        log_level="info",
        reload=True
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
    parser = argparse.ArgumentParser(description="Apoapsis Dashboard")
    subparsers = parser.add_subparsers(dest="command")

    serve_parser = subparsers.add_parser("serve", help="Start the web dashboard")
    seed_parser = subparsers.add_parser("seed", help="Seed sources into database")

    args = parser.parse_args()

    if args.command == "serve" or not args.command:
        _serve()
    elif args.command == "seed":
        _seed()

if __name__ == "__main__":
    main()
