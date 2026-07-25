"""Pipeline orchestrator for the dashboard."""

import time
import logging
from typing import List

from news_aggregator.aggregator import NewsAggregator
from news_aggregator.config import build_sources
from news_aggregator.extractors import Article
from apoapsis.database.connection import Database
from apoapsis.database.repositories.article import ArticleRepository
from apoapsis.database.repositories.source import SourceRepository
from apoapsis.database.repositories.pipeline import PipelineRunRepository
from apoapsis.pipeline.event_bus import EventBus

# Re-use the existing classifier
from news_aggregator.classifier import ArticleClassifier

logger = logging.getLogger(__name__)


class PipelineService:
    """Executes a single cycle: fetch -> filter -> classify -> save -> emit."""

    def __init__(self, db: Database, bus: EventBus):
        self.db = db
        self.bus = bus
        self.classifier = ArticleClassifier()
        # Ensure classifier ping happens
        if getattr(self.classifier, "available", True) is False:
            logger.warning("Classifier marks itself unavailable on init.")

    def run_cycle(self) -> None:
        logger.info("Starting pipeline cycle")
        start_time = time.monotonic()

        with self.db.transaction() as conn:
            run_repo = PipelineRunRepository(conn)
            run_id = run_repo.start_run()

        try:
            # 1. Prepare sources
            with self.db.session() as conn:
                source_repo = SourceRepository(conn)
                enabled_sources_rows = source_repo.get_enabled()
                enabled_names = {row["name"] for row in enabled_sources_rows}

                # We map the names back to their DB internal IDs for FKs
                source_id_map = {row["name"]: row["id"] for row in enabled_sources_rows}

            # We build them via the CLI config to ensure extracting logic is the same
            all_source_extractors = build_sources()
            active_extractors = [s for s in all_source_extractors if s.source_name in enabled_names]

            if not active_extractors:
                logger.warning("No active sources found. Cycle complete.")
                with self.db.transaction() as conn:
                    PipelineRunRepository(conn).complete_run(run_id, 0, 0, 0, 0)
                return

            # 2. Fetch all via aggregator
            agg = NewsAggregator()
            for ext in active_extractors:
                agg.add_source(ext)

            all_articles = agg.run()

            # 3. Filter only NEW articles
            with self.db.session() as conn:
                article_repo = ArticleRepository(conn)
                new_articles = []
                for a in all_articles:
                    if not article_repo.find_by_normalised_url(a.normalised_url):
                        new_articles.append(a)

            if not new_articles:
                logger.info(f"0 new articles out of {len(all_articles)} fetched.")
                with self.db.transaction() as conn:
                    PipelineRunRepository(conn).complete_run(run_id, len(all_articles), 0, 0, int((time.monotonic() - start_time)*1000))
                return

            logger.info(f"Found {len(new_articles)} new articles, classifying...")

            # 4. Classify new articles
            classified_articles = self.classifier.process_batch(new_articles)

            # 5. Save to database
            with self.db.transaction() as conn:
                article_repo = ArticleRepository(conn)
                # Map back to tuples (Article, source_id)
                articles_with_id = [
                    (a, source_id_map.get(a.source, 0)) for a in classified_articles
                    if a.source in source_id_map
                ]
                inserted_ids = article_repo.bulk_upsert(articles_with_id)

            # 6. Publish via EventBus
            # To fetch back full data for SSE (including categoriy colors, etc), we might want to query it.
            # But dict dump of Article is fast. Let's just push what we have.
            for article, pk_id in zip([t[0] for t in articles_with_id], inserted_ids):
                self.bus.publish({
                    "event": "new_article",
                    "data": {
                        "id": pk_id,
                        **article.to_dict(),
                        "category": article.category,
                        "source_type": article.source_type
                    }
                })

            duration_ms = int((time.monotonic() - start_time) * 1000)
            logger.info(f"Cycle completed in {duration_ms}ms: {len(all_articles)} fetched, {len(new_articles)} new, {len(inserted_ids)} saved.")

            with self.db.transaction() as conn:
                PipelineRunRepository(conn).complete_run(run_id, len(all_articles), len(new_articles), len(classified_articles), duration_ms)

        except Exception as e:
            logger.error(f"Pipeline cycle failed: {e}")
            with self.db.transaction() as conn:
                PipelineRunRepository(conn).fail_run(run_id)
