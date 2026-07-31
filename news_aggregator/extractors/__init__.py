"""
Base ``SourceExtractor`` abstract class — contract for all news-source extractors.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional
from urllib.parse import urlparse

if TYPE_CHECKING:
    from ..aggregator import RateLimiter  # noqa: TC004 — import needed for type hint

import requests


# ---------------------------------------------------------------------------
# Unified data model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Article:
    """A single normalized news item from any source.

    Attributes:
        title: Story headline.
        url: Permalink to the full article.
        source: Human-readable source name (e.g. ``"Hacker News"``).
        score: Community vote count (or ``0`` for editorial sources).
        source_type: ``"voting"`` if ``score`` reflects community votes,
            ``"editorial"`` if the source has no voting system.
        normalised_url: Canonicalised URL set by the dedup layer after
            fetching (always ``""`` at construction time).
        category: LLM-assigned relevance category (null in Phase 1).
            Set by future ``CategoryClassifier``.
    """

    title: str
    url: str
    source: str
    score: int
    source_type: str = "voting"  # "voting" | "editorial"
    normalised_url: str = ""  # populated post-fetch by dedup
    category: str | None = None  # set by future LLM classifier; null in Phase 1
    core_topic: str | None = None
    estimated_impact: str | None = None
    visual_potential: str | None = None


    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "url": self.url,
            "source": self.source,
            "score": self.score,
        }


# ---------------------------------------------------------------------------
# Base extractor interface
# ---------------------------------------------------------------------------


class SourceExtractor(ABC):
    """
    Abstract base for all news-source extractors.

    Subclass this to add new sources — RSS feeds, HTML scrapers, other APIs.
    The only contract: implement ``fetch()`` and return a list of Articles.

    See ``LobstersExtractor`` (JSON API) and ``GenericRSSExtractor`` (RSS)
    for concrete reference implementations.
    """

    #: Human-readable name surfaced in logs and as the ``source`` field value.
    source_name: str = ""

    #: Default User-Agent sent with every HTTP request.
    _USER_AGENT: str = (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )

    def __init__(self, limit: int = 5, timeout: int = 10) -> None:
        self.limit = limit
        self.timeout = timeout
        self.rate_limiter: RateLimiter | None = None
        self.log = logging.getLogger(self.__class__.__name__)

    @abstractmethod
    def fetch(self) -> list[Article]:
        """Fetch and return normalized articles from this source."""
        ...

    # ------------------------------------------------------------------
    # Shared HTTP helper — subclasses call this instead of raw requests
    # ------------------------------------------------------------------

    def _get(
        self,
        url: str,
        *,
        params: Optional[dict] = None,
        headers: Optional[dict] = None,
    ) -> requests.Response:
        """
        GET wrapper with shared error handling.
        Raises ``requests.HTTPError`` on 4xx/5xx so the pipeline can catch
        and skip the failing source without crashing.

        Sends a browser-like ``User-Agent`` by default to reduce chance of
        being blocked.  Subclasses can override ``self._USER_AGENT`` to
        customise.

        If a ``rate_limiter`` is set on this instance (injected by the
        ``NewsAggregator``), per-domain concurrency is throttled automatically.
        """
        domain = urlparse(url).netloc
        if self.rate_limiter is not None:
            self.rate_limiter.acquire(domain)

        self.log.debug("GET %s  params=%s", url, params)
        request_headers = dict(headers or {})
        request_headers.setdefault("User-Agent", self._USER_AGENT)
        try:
            response = requests.get(
                url,
                params=params,
                headers=request_headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response
        finally:
            if self.rate_limiter is not None:
                self.rate_limiter.release(domain)