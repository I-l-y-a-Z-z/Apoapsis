import pytest
import sqlite3
from pathlib import Path

from apoapsis.database.connection import Database
from apoapsis.database.migrate import run_migrations


@pytest.fixture
def db_connection(tmp_path: Path):
    """
    Creates a temporary SQLite database and runs all migrations.
    Yields a raw sqlite3.Connection.
    """
    db_file = tmp_path / "test.db"
    db = Database(db_file)

    with db.transaction() as conn:
        run_migrations(conn)

    # Yield a fresh connection for tests
    conn = db.get_connection()
    try:
        # Explicitly begin a transaction so tests can rollback if needed
        # Or just let them write to the tmp db, it gets thrown away anyway
        yield conn
    finally:
        conn.close()
