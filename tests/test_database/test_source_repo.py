import pytest
import sqlite3
import json
from apoapsis.database.repositories.source import SourceRepository

def test_source_crud(db_connection: sqlite3.Connection):
    repo = SourceRepository(db_connection)

    # Initial state should be empty
    assert len(repo.get_all()) == 0

    # Create
    source_id = repo.create_or_update(
        name="Test Source",
        source_type="voting",
        extractor_cls="test.Extractor",
        extractor_kwargs={"limit": 5},
        domain="test.com",
    )
    assert source_id > 0

    # Read
    source = repo.get_by_id(source_id)
    assert source is not None
    assert source["name"] == "Test Source"
    assert json.loads(source["extractor_kwargs"]) == {"limit": 5}
    assert source["enabled"] == 1

    # Read by name
    source2 = repo.get_by_name("Test Source")
    assert source2 is not None
    assert source2["id"] == source_id

    # Update existing
    source_id_updated = repo.create_or_update(
        name="Test Source",
        source_type="voting",
        extractor_cls="test.ExtractorV2",
        extractor_kwargs={"limit": 10},
        domain="test.com",
    )
    assert source_id_updated == source_id
    updated_source = repo.get_by_id(source_id)
    assert updated_source["extractor_cls"] == "test.ExtractorV2"

    # Toggle enabled
    repo.toggle_enabled(source_id, False)
    assert repo.get_by_id(source_id)["enabled"] == 0
    assert len(repo.get_enabled()) == 0

    repo.toggle_enabled(source_id, True)
    assert len(repo.get_enabled()) == 1
