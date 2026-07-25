"""Source management service."""

import logging
from typing import List

from news_aggregator.config import SOURCE_REGISTRY
from apoapsis.database.repositories.source import SourceRepository

logger = logging.getLogger(__name__)


class SourceService:
    def __init__(self, repo: SourceRepository):
        self.repo = repo

    def seed_from_config(self) -> None:
        """
        Reads the SOURCE_REGISTRY from the CLI package and upserts every
        source into the database.
        """
        logger.info(f"Seeding {len(SOURCE_REGISTRY)} sources from config.py...")
        count = 0
        for config in SOURCE_REGISTRY:
            try:
                self.repo.create_or_update(
                    name=config.name,
                    source_type=config.source_type.value,
                    extractor_cls=config.extractor_cls,
                    extractor_kwargs=config.extractor_kwargs,
                    domain=config.domain,
                    fetch_limit=config.limit,
                    fetch_timeout=config.timeout,
                    enabled=1
                )
                count += 1
            except Exception as e:
                logger.error(f"Failed to seed source {config.name}: {e}")

        logger.info(f"Successfully seeded {count} sources.")
