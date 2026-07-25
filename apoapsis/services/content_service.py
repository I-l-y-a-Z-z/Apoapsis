"""Service for on-demand content fetching."""

import logging
from typing import Dict, Any, Optional

import trafilatura

from apoapsis.database.connection import Database
from apoapsis.database.repositories.article import ArticleRepository

logger = logging.getLogger(__name__)

class ContentService:
    def __init__(self, db: Database):
        self.db = db

    def fetch_content(self, article_id: int) -> Dict[str, Any]:
        """Fetch article content if not already present."""
        with self.db.transaction() as conn:
            repo = ArticleRepository(conn)
            article = repo.find_by_id(article_id)

            if not article:
                raise ValueError("Article not found")

            # Cache hit
            if article["content"]:
                return {"id": article_id, "content": article["content"], "status": "ok"}

            try:
                # trafilatura fetch
                downloaded = trafilatura.fetch_url(article["url"])
                if downloaded is None:
                    error_msg = "Network error: could not fetch URL."
                    repo.update_content_error(article_id, error_msg)
                    return {"id": article_id, "content": None, "status": "error", "error": error_msg}

                content = trafilatura.extract(
                    downloaded,
                    include_comments=False,
                    include_tables=False,
                    output_format="txt"
                )

                if content:
                    repo.update_content(article_id, content)
                    return {"id": article_id, "content": content, "status": "ok"}
                else:
                    error_msg = "Extraction failed: no text could be extracted."
                    repo.update_content_error(article_id, error_msg)
                    return {"id": article_id, "content": None, "status": "error", "error": error_msg}

            except Exception as e:
                logger.error(f"Error fetching content for {article['url']}: {e}")
                repo.update_content_error(article_id, str(e))
                return {"id": article_id, "content": None, "status": "error", "error": str(e)}
