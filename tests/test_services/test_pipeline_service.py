import pytest
import sqlite3
import asyncio
from unittest.mock import patch, MagicMock

from apoapsis.database.connection import Database
from apoapsis.database.repositories.source import SourceRepository
from apoapsis.services.pipeline_service import PipelineService
from apoapsis.pipeline.event_bus import EventBus
from news_aggregator.extractors import Article

@pytest.fixture
def mock_classifier():
    with patch("apoapsis.services.pipeline_service.ArticleClassifier") as MockCls:
        instance = MockCls.return_value
        instance.available = True
        # Just return the same articles with a category
        instance.process_batch.side_effect = lambda articles: [
            Article(
                title=a.title,
                url=a.url,
                source=a.source,
                score=a.score,
                source_type=a.source_type,
                normalised_url=a.normalised_url,
                category="post"
            ) for a in articles
        ]
        yield instance

@pytest.fixture
def mock_aggregator():
    with patch("apoapsis.services.pipeline_service.NewsAggregator") as MockAgg:
        instance = MockAgg.return_value
        # Simulated run() returning 2 articles
        instance.run.return_value = [
            Article("Title 1", "http://a.com", "Test Source", 0, "editorial", "a.com"),
            Article("Title 2", "http://b.com", "Test Source", 0, "editorial", "b.com")
        ]
        yield instance

@pytest.fixture
def mock_resolve_extractor():
    with patch("apoapsis.services.pipeline_service.resolve_extractor") as MockResolve:
        class DummyExtractor:
            def __init__(self, **kwargs):
                self.source_name = kwargs.get("source_name", "Test Source")
                self.limit = kwargs.get("limit")
                self.timeout = kwargs.get("timeout")
        MockResolve.return_value = DummyExtractor
        yield MockResolve

@pytest.fixture
def real_db(tmp_path):
    from apoapsis.database.migrate import run_migrations
    db = Database(tmp_path / "pipeline.db")
    with db.transaction() as conn:
        run_migrations(conn)

    # Seed a source
    with db.transaction() as conn:
        repo = SourceRepository(conn)
        repo.create_or_update(
            name="Test Source",
            source_type="editorial",
            extractor_cls="test.Test",
            extractor_kwargs={}
        )
    return db

@pytest.mark.asyncio
async def test_full_cycle(real_db, mock_classifier, mock_aggregator, mock_resolve_extractor):
    bus = EventBus()
    queue = await bus.subscribe()

    service = PipelineService(real_db, bus)
    service.run_cycle()

    # Check Events
    events = []
    # Fetch all items in queue
    while not queue.empty():
        events.append(queue.get_nowait())

    # We expect 2 new_article events, 2 update_article events, and 1 cycle_complete event
    assert len(events) == 5
    assert events[0]["event"] == "new_article"
    assert events[0]["data"]["title"] == "Title 1"
    # The new_article event will not have the category yet since it is emitted *before* classification
    assert events[0]["data"]["llm_category"] is None

    assert events[2]["event"] == "update_article"
    assert events[2]["data"]["title"] == "Title 1"
    assert events[2]["data"]["llm_category"] == "post"

    # Check DB
    with real_db.session() as conn:
        articles = conn.execute("SELECT * FROM articles").fetchall()
        assert len(articles) == 2
        assert articles[0]["title"] == "Title 1"
        assert articles[0]["llm_category"] == "post"

        runs = conn.execute("SELECT * FROM pipeline_runs").fetchall()
        assert len(runs) == 1
        assert runs[0]["articles_fetched"] == 2
        assert runs[0]["articles_new"] == 2
