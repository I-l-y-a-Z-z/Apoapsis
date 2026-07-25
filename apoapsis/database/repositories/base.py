"""Base repository with common database helpers."""

import sqlite3
from typing import Any, Iterable, List, Optional


class BaseRepository:
    """Base class for all repositories, handling raw SQLite execution."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def _execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        return self.conn.execute(sql, params)

    def _fetchone(self, sql: str, params: tuple = ()) -> Optional[sqlite3.Row]:
        cursor = self._execute(sql, params)
        return cursor.fetchone()

    def _fetchall(self, sql: str, params: tuple = ()) -> List[sqlite3.Row]:
        cursor = self._execute(sql, params)
        return cursor.fetchall()

    def _execute_many(self, sql: str, params_list: Iterable[tuple]) -> None:
        self.conn.executemany(sql, params_list)
