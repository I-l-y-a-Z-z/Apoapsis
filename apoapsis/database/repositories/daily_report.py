"""Repository for managing daily report records."""

import json
import datetime
from typing import Optional

from apoapsis.database.repositories.base import BaseRepository


class DailyReportRepository(BaseRepository):

    def get_by_date(self, date_str: str) -> Optional[dict]:
        """Fetch a daily report by its date string (YYYY-MM-DD)."""
        row = self._fetchone(
            "SELECT * FROM daily_reports WHERE report_date = ?",
            (date_str,)
        )
        return self._deserialise(row) if row else None

    def get_today(self) -> Optional[dict]:
        """Fetch today's report if it exists."""
        return self.get_by_date(datetime.date.today().isoformat())

    def upsert(self, date_str: str, buckets: dict) -> None:
        """
        Insert or replace a report row for the given date.

        buckets keys: 'breaking', 'post', 'maybe', 'ignore' — each a list of dicts.
        llm_content_plan is left NULL; call update_llm_plan() once the LLM step completes.
        """
        self._execute(
            """
            INSERT INTO daily_reports
                (report_date, breaking_articles, post_articles, maybe_articles, ignore_articles,
                 llm_content_plan, updated_at)
            VALUES (?, ?, ?, ?, ?, NULL, datetime('now'))
            ON CONFLICT(report_date) DO UPDATE SET
                breaking_articles = excluded.breaking_articles,
                post_articles     = excluded.post_articles,
                maybe_articles    = excluded.maybe_articles,
                ignore_articles   = excluded.ignore_articles,
                llm_content_plan  = NULL,
                updated_at        = datetime('now')
            """,
            (
                date_str,
                json.dumps(buckets.get("breaking", [])),
                json.dumps(buckets.get("post", [])),
                json.dumps(buckets.get("maybe", [])),
                json.dumps(buckets.get("ignore", [])),
            )
        )

    def update_llm_plan(self, date_str: str, plan: str) -> None:
        """Patch the llm_content_plan field on an existing report row."""
        self._execute(
            """
            UPDATE daily_reports
            SET llm_content_plan = ?, updated_at = datetime('now')
            WHERE report_date = ?
            """,
            (plan, date_str)
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _deserialise(self, row) -> dict:
        """Convert a sqlite3.Row to a dict with JSON columns decoded."""
        d = dict(row)
        for col in ("breaking_articles", "post_articles", "maybe_articles", "ignore_articles"):
            d[col] = json.loads(d[col]) if d.get(col) else []
        return d
