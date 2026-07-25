"""
HuggingFace Daily Papers extractor — public JSON API, no auth required.

Papers With Code was acquired and its trending-papers feature now lives at
huggingface.co/papers.  The underlying REST API returns the same community-
upvoted paper list and is the recommended replacement for the discontinued
paperswithcode.com RSS feed.
"""

from __future__ import annotations

from ..extractors import Article, SourceExtractor


class HuggingFacePapersExtractor(SourceExtractor):
    """
    Fetches trending AI/ML papers from HuggingFace Daily Papers.

    Uses the public ``/api/papers`` endpoint — no authentication or API key
    required.  Each paper carries a community ``upvotes`` count, making this
    a *voting* source comparable to Hacker News or Lobste.rs.

    Endpoint:
      * GET https://huggingface.co/api/papers?limit=N
        Returns a JSON array sorted by recency (most-recent first).

    Key fields used:
      * ``id``          — ArXiv paper ID (used to build the canonical URL)
      * ``title``       — paper title (plain text, no LaTeX)
      * ``upvotes``     — community upvote count
      * ``publishedAt`` — ISO-8601 publication date (unused here, available
                          if a future phase wants date-based filtering)
    """

    source_name = "HuggingFace Papers"
    _ENDPOINT = "https://huggingface.co/api/papers"
    _PAPER_URL = "https://huggingface.co/papers/{paper_id}"

    def fetch(self) -> list[Article]:
        self.log.info(
            "Fetching top %d papers from %s …", self.limit, self.source_name
        )

        items = self._get(self._ENDPOINT, params={"limit": self.limit}).json()

        articles: list[Article] = []
        for item in items[: self.limit]:
            paper_id = item.get("id", "")
            title = item.get("title", "(no title)").strip()
            upvotes = item.get("upvotes", 0)
            url = self._PAPER_URL.format(paper_id=paper_id)

            articles.append(
                Article(
                    title=title,
                    url=url,
                    source=self.source_name,
                    score=upvotes,
                    source_type="voting",
                )
            )

        self.log.info("  v %d papers retrieved", len(articles))
        return articles
