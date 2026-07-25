#!/usr/bin/env python3
"""Script to seed the sources table from news_aggregator/config.py."""

import logging
import sys

from apoapsis.config import settings
from apoapsis.database.connection import Database
from apoapsis.database.migrate import run_migrations
from apoapsis.database.repositories.source import SourceRepository
from apoapsis.services.source_service import SourceService

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


def main() -> None:
    db = Database(settings.db_path)

    # Ensure migrations are applied first
    with db.transaction() as conn:
        run_migrations(conn)

    with db.transaction() as conn:
        repo = SourceRepository(conn)
        svc = SourceService(repo)
        svc.seed_from_config()


if __name__ == "__main__":
    main()
