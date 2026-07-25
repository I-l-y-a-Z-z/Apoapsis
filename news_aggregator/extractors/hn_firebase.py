"""
Hacker News extractor — official Firebase REST API.
"""

from __future__ import annotations

from ..extractors import Article, SourceExtractor


class HackerNewsExtractor(SourceExtractor):
    """
    Fetches top stories from the official Hacker News Firebase REST API.

    Endpoints:
      * GET /v0/topstories.json → ordered list of item IDs (up to 500)
      * GET /v0/item/{id}.json  → full item payload

    Stories without an external URL (Ask HN / Show HN / polls) fall back
    to their HN discussion permalink so every Article always has a URL.
    """

    source_name = "Hacker News"
    _BASE = "https://hacker-news.firebaseio.com/v0"

    def fetch(self) -> list[Article]:
        self.log.info("Fetching top %d stories from %s …", self.limit, self.source_name)

        top_ids: list[int] = self._get(f"{self._BASE}/topstories.json").json()

        articles: list[Article] = []
        for story_id in top_ids[: self.limit]:
            item = self._get(f"{self._BASE}/item/{story_id}.json").json()

            url = item.get("url") or f"https://news.ycombinator.com/item?id={story_id}"

            articles.append(
                Article(
                    title=item.get("title", "(no title)"),
                    url=url,
                    source=self.source_name,
                    score=item.get("score", 0),
                    source_type="voting",
                )
            )

        self.log.info("  ✓ %d articles retrieved", len(articles))
        return articles