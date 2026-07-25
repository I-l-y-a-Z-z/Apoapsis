import pytest
import sqlite3
from apoapsis.database.repositories.category import LlmCategoryRepository, UserCategoryRepository

def test_llm_category_repo_seeded(db_connection: sqlite3.Connection):
    repo = LlmCategoryRepository(db_connection)
    cats = repo.get_all()
    assert len(cats) == 4
    names = {c["name"] for c in cats}
    assert names == {"ignore", "maybe", "post", "breaking"}

def test_llm_category_repo_get_by_name(db_connection: sqlite3.Connection):
    repo = LlmCategoryRepository(db_connection)
    cat = repo.get_by_name("breaking")
    assert cat is not None
    assert cat["color"] == "#ef4444"

def test_user_category_crud(db_connection: sqlite3.Connection):
    repo = UserCategoryRepository(db_connection)

    # Pre-seeded categories
    cats = repo.get_all()
    assert len(cats) == 2
    assert cats[0]["name"] == "To Investigate"

    # Create
    cat_id = repo.create("Read Later", "#10b981", "📚")
    assert cat_id > 0

    # Get by ID
    cat = repo.get_by_id(cat_id)
    assert cat is not None
    assert cat["name"] == "Read Later"

    # Update
    repo.update(cat_id, "Read Soon", "#10b982", "📚")
    cat = repo.get_by_id(cat_id)
    assert cat["name"] == "Read Soon"
    assert cat["color"] == "#10b982"

    # Delete
    repo.delete(cat_id)
    assert repo.get_by_id(cat_id) is None
