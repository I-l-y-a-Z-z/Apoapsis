"""Repository for tracking background pipeline runs and errors."""

from typing import List, Optional
import sqlite3

from .base import BaseRepository


class PipelineRunRepository(BaseRepository):

    def start_run(self) -> int:
        cursor = self._execute("INSERT INTO pipeline_runs (started_at, status) VALUES (datetime('now'), 'running')")
        return cursor.lastrowid

    def complete_run(self, run_id: int, fetched: int, new: int, classified: int, duration_ms: int) -> None:
        self._execute(
            """
            UPDATE pipeline_runs
            SET completed_at = datetime('now'),
                articles_fetched = ?,
                articles_new = ?,
                articles_classified = ?,
                duration_ms = ?,
                status = 'completed'
            WHERE id = ?
            """,
            (fetched, new, classified, duration_ms, run_id)
        )

    def fail_run(self, run_id: int) -> None:
        self._execute(
            "UPDATE pipeline_runs SET completed_at = datetime('now'), status = 'failed' WHERE id = ?",
            (run_id,)
        )

    def get_recent_runs(self, limit: int = 10) -> List[sqlite3.Row]:
        return self._fetchall("SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT ?", (limit,))

    def log_source_error(self, run_id: int, source_name: str, error_type: str, error_message: str) -> None:
        self._execute(
            """
            INSERT INTO pipeline_errors (pipeline_run_id, source_name, error_type, error_message)
            VALUES (?, ?, ?, ?)
            """,
            (run_id, source_name, error_type, error_message)
        )
