import pytest
import sqlite3
from apoapsis.database.repositories.article import ArticleRepository
from apoapsis.database.repositories.source import SourceRepository
from news_aggregator.extractors import Article

@pytest.fixture
def source_id(db_connection: sqlite3.Connection):
    repo = SourceRepository(db_connection)
    return repo.create_or_update(
        name="Test Feed",
        source_type="editorial",
        extractor_cls="test.Test",
        extractor_kwargs={}
    )

def test_article_bulk_upsert_and_read(db_connection: sqlite3.Connection, source_id: int):
    repo = ArticleRepository(db_connection)

    articles = [
        (Article("Title 1", "http://a.com", "Test Feed", 0, "editorial", "a.com", "post"), source_id),
        (Article("Title 2", "http://b.com", "Test Feed", 0, "editorial", "b.com", "ignore"), source_id),
    ]

    # Insert
    inserted_ids = repo.bulk_upsert(articles)
    assert len(inserted_ids) == 2

    # Fetch
    feed = repo.get_feed()
    assert len(feed) == 2

    # Try inserting dupe url
    dupes = [
        (Article("Title 1 Changed", "http://a.com", "Test Feed", 5, "editorial", "a.com", "post"), source_id),
    ]
    dupe_ids = repo.bulk_upsert(dupes)
    assert len(dupe_ids) == 1
    assert dupe_ids[0] == inserted_ids[0] # Returned same ID

    # Exact count is still 2
    assert len(repo.get_feed()) == 2

def test_article_updates(db_connection: sqlite3.Connection, source_id: int):
    repo = ArticleRepository(db_connection)

    articles = [
        (Article("Title 1", "http://a.com", "...", 0, "editorial", "a.com", "post"), source_id)
    ]
    inserted_ids = repo.bulk_upsert(articles)
    article_id = inserted_ids[0]

    # Content
    repo.update_content(article_id, "This is the body.")
    a = repo.find_by_id(article_id)
    assert a["content"] == "This is the body."
    assert a["content_fetched_at"] is not None

    # Error
    repo.update_content_error(article_id, "404 Not Found")
    a = repo.find_by_id(article_id)
    assert a["content_fetch_error"] == "404 Not Found"

    # Category, Read, Bookmark, Notes
    repo.set_user_category(article_id, 1)
    repo.set_read(article_id, True)
    repo.set_bookmarked(article_id, True)
    repo.update_notes(article_id, "Cool article")

    a = repo.find_by_id(article_id)
    assert a["user_category_id"] == 1
    assert a["read"] == 1
    assert a["bookmarked"] == 1
    assert a["notes"] == "Cool article"
