"""
Hacker News extractor — Algolia Search API (faster, single-request batch).
"""

from __future__ import annotations

from ..extractors import Article, SourceExtractor


class HackerNewsAlgoliaExtractor(SourceExtractor):
    """
    Alternative HN extractor using the Algolia Search API.

    Advantages over the Firebase extractor:
      * Single HTTP request instead of N+1 (one per story).
      * Supports richer filtering (date ranges, type, tags).

    Use this when you need speed or want to query by recency rather than
    "top" ranking.  Swap it in via ``aggregator.add_source()``.

    Endpoint:
      * GET https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=5
    """

    source_name = "Hacker News"
    _BASE = "https://hn.algolia.com/api/v1/search"

    def fetch(self) -> list[Article]:
        self.log.info(
            "Fetching top %d front-page stories from HN (Algolia) …", self.limit
        )

        data = self._get(
            self._BASE,
            params={"tags": "front_page", "hitsPerPage": self.limit},
        ).json()

        articles: list[Article] = []
        for hit in data.get("hits", [])[: self.limit]:
            story_id = hit.get("objectID", "")
            url = hit.get("url") or f"https://news.ycombinator.com/item?id={story_id}"

            articles.append(
                Article(
                    title=hit.get("title", "(no title)"),
                    url=url,
                    source=self.source_name,
                    score=hit.get("points", 0),
                    source_type="voting",
                )
            )

        self.log.info("  ✓ %d articles retrieved", len(articles))
        return articles