"""
Base ``SourceExtractor`` abstract class — contract for all news-source extractors.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

import requests


# ---------------------------------------------------------------------------
# Unified data model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Article:
    """A single normalized news item from any source."""

    title: str
    url: str
    source: str
    score: int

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

    See ``LobstersExtractor`` (JSON API) and ``TechCrunchExtractor`` (RSS)
    for concrete reference implementations.
    """

    #: Human-readable name surfaced in logs and as the ``source`` field value.
    source_name: str = ""

    def __init__(self, limit: int = 5, timeout: int = 10) -> None:
        self.limit = limit
        self.timeout = timeout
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
        """
        self.log.debug("GET %s  params=%s", url, params)
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response