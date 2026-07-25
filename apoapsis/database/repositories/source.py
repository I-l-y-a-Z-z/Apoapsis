"""Repository for news sources."""

import json
from typing import List, Optional, Any
import sqlite3

from .base import BaseRepository


class SourceRepository(BaseRepository):

    def get_all(self) -> List[sqlite3.Row]:
        return self._fetchall("SELECT * FROM sources ORDER BY name ASC")

    def get_enabled(self) -> List[sqlite3.Row]:
        return self._fetchall("SELECT * FROM sources WHERE enabled = 1 ORDER BY name ASC")

    def get_by_id(self, source_id: int) -> Optional[sqlite3.Row]:
        return self._fetchone("SELECT * FROM sources WHERE id = ?", (source_id,))

    def get_by_name(self, name: str) -> Optional[sqlite3.Row]:
        return self._fetchone("SELECT * FROM sources WHERE name = ?", (name,))

    def create_or_update(
        self,
        name: str,
        source_type: str,
        extractor_cls: str,
        extractor_kwargs: dict,
        domain: str = "",
        fetch_limit: int = 10,
        fetch_timeout: int = 10,
        enabled: int = 1
    ) -> int:
        """Upsert a source based on its name."""
        existing = self.get_by_name(name)
        kwargs_json = json.dumps(extractor_kwargs)

        if existing:
            self._execute(
                """
                UPDATE sources SET
                    source_type = ?,
                    extractor_cls = ?,
                    extractor_kwargs = ?,
                    domain = ?,
                    fetch_limit = ?,
                    fetch_timeout = ?,
                    enabled = ?,
                    updated_at = datetime('now')
                WHERE id = ?
                """,
                (source_type, extractor_cls, kwargs_json, domain, fetch_limit, fetch_timeout, enabled, existing["id"])
            )
            return existing["id"]
        else:
            cursor = self._execute(
                """
                INSERT INTO sources
                (name, source_type, extractor_cls, extractor_kwargs, domain, fetch_limit, fetch_timeout, enabled)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (name, source_type, extractor_cls, kwargs_json, domain, fetch_limit, fetch_timeout, enabled)
            )
            return cursor.lastrowid

    def toggle_enabled(self, source_id: int, enabled: bool) -> None:
        self._execute("UPDATE sources SET enabled = ?, updated_at = datetime('now') WHERE id = ?",
                      (1 if enabled else 0, source_id))
