"""Pipeline orchestrator for the dashboard."""

import time
import logging
import json
from typing import List, Tuple

from news_aggregator.aggregator import NewsAggregator
from news_aggregator.config import resolve_extractor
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

                # We map the names back to their DB internal IDs for FKs
                source_id_map = {row["name"]: row["id"] for row in enabled_sources_rows}

            # Build our extractors dynamically from the DB configuration
            active_extractors = []
            for row in enabled_sources_rows:
                ext_path = row["extractor_cls"]
                try:
                    klass = resolve_extractor(ext_path)
                    kwargs = json.loads(row["extractor_kwargs"]) if row["extractor_kwargs"] else {}
                    kwargs.setdefault("limit", row["fetch_limit"])
                    kwargs.setdefault("timeout", row["fetch_timeout"])
                    active_extractors.append(klass(**kwargs))
                except Exception as e:
                    logger.error(f"Failed to instantiate extractor {ext_path} for DB id {row['id']}: {e}")

            if not active_extractors:
                logger.warning("No active sources found. Cycle complete.")
                with self.db.transaction() as conn:
                    PipelineRunRepository(conn).complete_run(run_id, 0, 0, 0, 0)
                self.bus.publish({"event": "cycle_complete", "data": {}})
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
                self.bus.publish({"event": "cycle_complete", "data": {}})
                return

            logger.info(f"Found {len(new_articles)} new articles, saving instantly...")

            # 3.5. Save to database immediately (unclassified) so users see them instantly
            with self.db.transaction() as conn:
                article_repo = ArticleRepository(conn)
                initial_articles_with_id = [
                    (a, source_id_map.get(a.source, 0)) for a in new_articles
                    if a.source in source_id_map
                ]
                inserted_ids = article_repo.bulk_upsert(initial_articles_with_id)

            # Broadcast new unclassified articles to the UI immediately
            for pk_id in inserted_ids:
                with self.db.session() as read_conn:
                    full_article = dict(ArticleRepository(read_conn).find_by_id(pk_id))
                self.bus.publish({
                    "event": "new_article",
                    "data": full_article
                })

            logger.info("Gathering articles for classification...")

            # Extract the actual PKs so we know what to update later
            articles_to_classify: List[Tuple[Article, int]] = []

            # Re-fetch unclassified items that are stuck in the database (including the ones just inserted!)
            with self.db.session() as read_conn:
                unclass_rows = ArticleRepository(read_conn).get_unclassified()
                for r in unclass_rows:
                    a = Article(
                        title=r["title"],
                        url=r["url"],
                        normalised_url=r["normalised_url"],
                        source=r["source"], # note: need source name not ID for the dataclass
                        score=r["score"],
                        source_type=r["source_type"]
                    )
                    articles_to_classify.append((a, r["id"]))

            if not articles_to_classify:
                logger.info("Nothing to classify. Cycle complete.")
                with self.db.transaction() as conn:
                    PipelineRunRepository(conn).complete_run(run_id, len(all_articles), len(new_articles), 0, int((time.monotonic() - start_time)*1000))
                self.bus.publish({"event": "cycle_complete", "data": {}})
                return

            logger.info(f"Classifying {len(articles_to_classify)} unclassified articles...")

            # 4. Classify all pending articles
            batch_objects = [tup[0] for tup in articles_to_classify]
            classified_articles = self.classifier.process_batch(batch_objects)

            # Map back the result strings and new fields to the PK IDs
            classified_pk_map = []
            for i, a in enumerate(classified_articles):
                stuck_a, pk_id = articles_to_classify[i]
                cat_val = a.category or getattr(a, 'classification', None)
                if cat_val:
                     classified_pk_map.append((
                         pk_id, 
                         cat_val,
                         getattr(a, 'core_topic', ''),
                         getattr(a, 'estimated_impact', ''),
                         getattr(a, 'visual_potential', '')
                     ))

            # 5. Save classification and advanced fields to database
            with self.db.transaction() as conn:
                article_repo = ArticleRepository(conn)

                for pk_id, cat, topic, impact, visual in classified_pk_map:
                    article_repo.update_classification(pk_id, cat, topic, impact, visual)


            # Broadcast update events to UI so the "Classifying..." badge swaps to the real category
            for pk_id, *rest in classified_pk_map:
                with self.db.session() as read_conn:
                    full_article = dict(ArticleRepository(read_conn).find_by_id(pk_id))
                self.bus.publish({
                    "event": "update_article",
                    "data": full_article
                })

            duration_ms = int((time.monotonic() - start_time) * 1000)
            logger.info(f"Cycle completed in {duration_ms}ms: {len(all_articles)} fetched, {len(new_articles)} new, {len(inserted_ids)} saved.")

            with self.db.transaction() as conn:
                PipelineRunRepository(conn).complete_run(run_id, len(all_articles), len(new_articles), len(classified_articles), duration_ms)

            # Broadcast final completion so empty or full, UI timer always resets
            self.bus.publish({"event": "cycle_complete", "data": {}})

        except Exception as e:
            logger.error(f"Pipeline cycle failed: {e}")
            with self.db.transaction() as conn:
                PipelineRunRepository(conn).fail_run(run_id)
