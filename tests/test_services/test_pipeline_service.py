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
def mock_build_sources():
    with patch("apoapsis.services.pipeline_service.build_sources") as MockBuild:
        # Build sources should return an extractor with the same source_name
        class DummyExtractor:
            source_name = "Test Source"
        MockBuild.return_value = [DummyExtractor()]
        yield MockBuild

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
async def test_full_cycle(real_db, mock_classifier, mock_aggregator, mock_build_sources):
    bus = EventBus()
    queue = await bus.subscribe()

    service = PipelineService(real_db, bus)
    service.run_cycle()

    # Check Events
    events = []
    # Fetch all items in queue
    while not queue.empty():
        events.append(queue.get_nowait())

    assert len(events) == 2
    assert events[0]["event"] == "new_article"
    assert events[0]["data"]["title"] == "Title 1"
    assert events[0]["data"]["category"] == "post"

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
