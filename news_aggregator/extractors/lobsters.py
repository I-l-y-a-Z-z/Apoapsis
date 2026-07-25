"""
Lobste.rs extractor — public JSON API, no auth required.
"""

from __future__ import annotations

from ..extractors import Article, SourceExtractor


class LobstersExtractor(SourceExtractor):
    """
    Fetches hottest stories from Lobste.rs via its public JSON API.

    Lobste.rs is a curated, invite-only tech link aggregator with a voting
    system similar to HN.  No authentication or rate-limit headers required.

    Endpoint:
      * GET https://lobste.rs/hottest.json
        Returns up to 25 items sorted by hotness score.

    Key fields used:
      * ``title``        — story headline
      * ``url``          — external link (falls back to ``comments_url``
                           for ask/discuss threads that have no external URL)
      * ``score``        — community upvote count
      * ``short_id_url`` — canonical Lobste.rs permalink (unused here but
                           available if you want the discussion link instead)
    """

    source_name = "Lobste.rs"
    _ENDPOINT = "https://lobste.rs/hottest.json"

    def fetch(self) -> list[Article]:
        self.log.info(
            "Fetching top %d hottest stories from %s ...", self.limit, self.source_name
        )

        items = self._get(self._ENDPOINT).json()

        articles: list[Article] = []
        for item in items[: self.limit]:
            # Ask/discuss threads have an empty ``url``; fall back to the
            # Lobste.rs comments page so every Article always has a URL.
            url = item.get("url") or item.get("comments_url", "")

            articles.append(
                Article(
                    title=item.get("title", "(no title)"),
                    url=url,
                    source=self.source_name,
                    score=item.get("score", 0),
                    source_type="voting",
                )
            )

        self.log.info("  v %d articles retrieved", len(articles))
        return articles