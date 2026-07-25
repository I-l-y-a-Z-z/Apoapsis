"""Database connection management."""

import sqlite3
import logging
from pathlib import Path
from contextlib import contextmanager
from typing import Generator

logger = logging.getLogger(__name__)

class Database:
    """Manages SQLite connection lifecycle and configuration."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self._ensure_directory()

    def _ensure_directory(self) -> None:
        """Ensure the directory for the database exists."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def get_connection(self) -> sqlite3.Connection:
        """
        Create a new SQLite connection configured for concurrent access.
        Row factory is set to sqlite3.Row for dict-like access.
        """
        # Connect to DB; creates if not exists
        conn = sqlite3.connect(
            self.db_path,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
            timeout=20.0,
            check_same_thread=False
        )

        # Enable WAL mode for concurrent readers/writers
        conn.execute("PRAGMA journal_mode=WAL")
        # Foreign key support must be enabled per-connection in SQLite
        conn.execute("PRAGMA foreign_keys=ON")
        # Busy timeout to avoid database locked errors
        conn.execute("PRAGMA busy_timeout=5000")

        conn.row_factory = sqlite3.Row
        return conn

    @contextmanager
    def transaction(self) -> Generator[sqlite3.Connection, None, None]:
        """Provides a transactional scope around a series of operations."""
        conn = self.get_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextmanager
    def session(self) -> Generator[sqlite3.Connection, None, None]:
        """Provides a connection without explicit transaction management."""
        conn = self.get_connection()
        try:
            yield conn
        finally:
            conn.close()
