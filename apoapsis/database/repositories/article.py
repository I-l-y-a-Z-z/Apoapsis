"""Repository for managing articles."""

from typing import List, Optional, Tuple, Any
import sqlite3

from .base import BaseRepository
from news_aggregator.extractors import Article


class ArticleRepository(BaseRepository):

    def find_by_id(self, article_id: int) -> Optional[sqlite3.Row]:
        query = '''
            SELECT a.*, s.name as source, uc.name as user_category_name, uc.color as user_category_color, uc.icon as user_category_icon
            FROM articles a
            LEFT JOIN sources s ON a.source_id = s.id
            LEFT JOIN user_categories uc ON a.user_category_id = uc.id
            WHERE a.id = ?
        '''
        return self._fetchone(query, (article_id,))

    def find_by_url(self, url: str) -> Optional[sqlite3.Row]:
        return self._fetchone("SELECT * FROM articles WHERE url = ?", (url,))

    def find_by_normalised_url(self, normalised_url: str) -> Optional[sqlite3.Row]:
        """Used to check if an article has been seen before (simulates SeenState)."""
        return self._fetchone("SELECT * FROM articles WHERE normalised_url = ?", (normalised_url,))

    def get_feed(self, limit: int = 50, offset: int = 0, **filters) -> List[sqlite3.Row]:
        """Get articles with optional filters."""
        query = """
            SELECT
                a.*,
                s.name as source,
                uc.name as user_category_name,
                uc.color as user_category_color,
                uc.icon as user_category_icon
            FROM articles a
            LEFT JOIN sources s ON a.source_id = s.id
            LEFT JOIN user_categories uc ON a.user_category_id = uc.id
            WHERE 1=1
        """
        params: List[Any] = []

        if filters.get("unread_only"):
            query += " AND a.read = 0"
        if filters.get("bookmarked_only"):
            query += " AND a.bookmarked = 1"
        if filters.get("source_id"):
            query += " AND a.source_id = ?"
            params.append(filters["source_id"])
        if filters.get("llm_category") and filters["llm_category"] != "all":
            if filters["llm_category"] == "none":
                query += " AND a.llm_category IS NULL"
            else:
                query += " AND a.llm_category = ?"
                params.append(filters["llm_category"])
        if filters.get("user_category_id"):
            query += " AND a.user_category_id = ?"
            params.append(filters["user_category_id"])
        if filters.get("search"):
            query += " AND (a.title LIKE ? OR a.content LIKE ?)"
            search_pattern = f"%{filters['search']}%"
            params.extend([search_pattern, search_pattern])

        query += " ORDER BY a.first_seen_at DESC LIMIT ? OFFSET ?"
        if limit == 0: limit = -1
        params.extend([limit, offset])

        return self._fetchall(query, tuple(params))

    def get_unclassified(self) -> List[sqlite3.Row]:
        """Fetch articles that have no llm_category yet."""
        query = """
            SELECT a.*, s.name as source
            FROM articles a
            LEFT JOIN sources s ON a.source_id = s.id
            WHERE a.llm_category IS NULL
        """
        return self._fetchall(query)

    def update_llm_category(self, pk_id: int, category: str) -> None:
        """Explicitly update the llm category of an existing article."""
        self._execute("UPDATE articles SET llm_category = ? WHERE id = ?", (category, pk_id))

    def bulk_upsert(self, articles_with_source_id: List[Tuple[Article, int]]) -> List[int]:
        """
        Upsert a batch of articles.
        Returns the inserted row IDs.
        """
        inserted_ids = []
        for article, source_id in articles_with_source_id:
            # We use INSERT OR IGNORE, tracking by canonical URL
            # If we need updates later, this can become an UPSERT.
            row = self._fetchone(
                "SELECT id FROM articles WHERE url = ? OR normalised_url = ?",
                (article.url, article.normalised_url)
            )
            if row:
                # Exists already (collision in this batch or previous runtime)
                # Could update score here if we wanted.
                inserted_ids.append(row["id"])
            else:
                cursor = self._execute(
                    """
                    INSERT INTO articles (
                        title, url, normalised_url, source_id, score, source_type, llm_category
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        article.title,
                        article.url,
                        article.normalised_url,
                        source_id,
                        article.score,
                        article.source_type,
                        article.category
                    )
                )
                if cursor.lastrowid:
                    inserted_ids.append(cursor.lastrowid)
        return inserted_ids

    def get_last_24h(self) -> List[dict]:
        """
        Return all articles ingested in the last 24 hours as plain dicts.

        Only the fields needed for the daily report are selected.
        Grouping and JSON serialisation are handled by the service layer.
        """
        rows = self._fetchall(
            """
            SELECT
                a.id,
                a.title,
                a.url,
                s.name  AS source,
                a.llm_category,
                a.core_topic,
                a.estimated_impact,
                a.visual_potential,
                a.first_seen_at
            FROM articles a
            LEFT JOIN sources s ON a.source_id = s.id
            WHERE a.created_at > datetime('now', '-24 hours')
            ORDER BY a.first_seen_at DESC
            """
        )
        return [dict(r) for r in rows]

    def update_content(self, article_id: int, content: str) -> None:
        self._execute(
            """
            UPDATE articles
            SET content = ?, content_fetched_at = datetime('now'), content_fetch_error = NULL
            WHERE id = ?
            """,
            (content, article_id)
        )

    def update_content_error(self, article_id: int, error: str) -> None:
        self._execute(
            """
            UPDATE articles
            SET content_fetch_error = ?, content_fetched_at = datetime('now')
            WHERE id = ?
            """,
            (error, article_id)
        )

    def set_user_category(self, article_id: int, cat_id: Optional[int]) -> None:
        self._execute("UPDATE articles SET user_category_id = ?, updated_at = datetime('now') WHERE id = ?",
                      (cat_id, article_id))

    def set_read(self, article_id: int, read: bool) -> None:
        self._execute("UPDATE articles SET read = ?, updated_at = datetime('now') WHERE id = ?",
                      (1 if read else 0, article_id))

    def set_bookmarked(self, article_id: int, bookmarked: bool) -> None:
        self._execute("UPDATE articles SET bookmarked = ?, updated_at = datetime('now') WHERE id = ?",
                      (1 if bookmarked else 0, article_id))

    def update_notes(self, article_id: int, notes: str) -> None:
        self._execute("UPDATE articles SET notes = ?, updated_at = datetime('now') WHERE id = ?",
                      (notes, article_id))

    def update_classification(self, article_id: int, category: str, core_topic: str = "", estimated_impact: str = "", visual_potential: str = "") -> None:
        """Update the LLM categorisation along with advanced fields for an existing article."""
        sql = '''
            UPDATE articles 
            SET llm_category = ?, 
                core_topic = ?, 
                estimated_impact = ?, 
                visual_potential = ?,
                updated_at = datetime('now')
            WHERE id = ?
        '''
        self._execute(sql, (category, core_topic, estimated_impact, visual_potential, article_id))
