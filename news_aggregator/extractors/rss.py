"""
Generic RSS/Atom feed extractor — handles both RSS 2.0 and Atom 1.0
using the standard library ``xml.etree.ElementTree``.

No third-party feed-parser library required.
"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from enum import Enum

from ..extractors import Article, SourceExtractor


# ---------------------------------------------------------------------------
# Atom namespace helpers
# ---------------------------------------------------------------------------

_ATOM_NS = "http://www.w3.org/2005/Atom"

# ElementTree's ``{uri}localname`` syntax for finding namespaced elements.
_ATOM_ENTRY = f"{{{_ATOM_NS}}}entry"
_ATOM_TITLE = f"{{{_ATOM_NS}}}title"
_ATOM_LINK = f"{{{_ATOM_NS}}}link"


class FeedType(Enum):
    RSS = "rss"
    ATOM = "atom"


class GenericRSSExtractor(SourceExtractor):
    """
    A single extractor class for **any** RSS 2.0 or Atom 1.0 feed.

    Configured entirely via constructor arguments — no subclassing needed::

        GenericRSSExtractor(
            name="Ars Technica",
            feed_url="https://feeds.arstechnica.com/arstechnica/index",
            feed_type=FeedType.RSS,
        )

    ``name`` is used as ``Article.source`` and in log messages.
    ``feed_type`` is optional — when omitted the class auto-detects
    RSS vs Atom by inspecting the XML root tag.

    Score semantics:
        Editorial RSS/Atom feeds carry no community vote count.
        ``score`` is set to ``0`` for every article.  A future phase
        could substitute comment counts, social shares, or an
        editorial priority weight.
    """

    source_name: str = ""  # overridden at construction via ``name``

    def __init__(
        self,
        name: str,
        feed_url: str,
        feed_type: FeedType | str | None = None,
        limit: int = 5,
        timeout: int = 10,
    ) -> None:
        super().__init__(limit=limit, timeout=timeout)
        self.source_name = name
        self.feed_url = feed_url
        # Accept both ``FeedType.RSS`` and the plain string ``"rss"``
        self.feed_type = FeedType(feed_type) if isinstance(feed_type, str) else feed_type
        self.log = logging.getLogger(f"{self.__class__.__name__}[{name}]")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fetch(self) -> list[Article]:
        self.log.info("Fetching latest %d posts from %s …", self.limit, self.source_name)

        response = self._get(self.feed_url)
        root = ET.fromstring(response.content)

        feed_type = self.feed_type or self._detect_type(root)
        self.log.debug("Detected feed type: %s", feed_type.value)

        if feed_type == FeedType.RSS:
            return self._parse_rss(root)
        return self._parse_atom(root)

    # ------------------------------------------------------------------
    # Feed-type detection
    # ------------------------------------------------------------------

    @staticmethod
    def _detect_type(root: ET.Element) -> FeedType:
        tag: str = root.tag
        # ``tag`` may or may not carry the namespace prefix — check suffix.
        if tag == "rss" or tag.endswith("}rss"):
            return FeedType.RSS
        if tag == "feed" or tag.endswith("}feed"):
            return FeedType.ATOM
        raise ValueError(f"Unknown feed root tag: {tag}")

    # ------------------------------------------------------------------
    # RSS 2.0 parser
    # ------------------------------------------------------------------

    def _parse_rss(self, root: ET.Element) -> list[Article]:
        channel = root.find("channel")
        if channel is None:
            self.log.warning("RSS feed missing <channel> element — skipping.")
            return []

        articles: list[Article] = []
        for item in channel.findall("item")[: self.limit]:
            title = (item.findtext("title") or "(no title)").strip()
            url = (item.findtext("link") or "").strip()

            articles.append(Article(title=title, url=url, source=self.source_name, score=0))

        return articles

    # ------------------------------------------------------------------
    # Atom 1.0 parser
    # ------------------------------------------------------------------

    def _parse_atom(self, root: ET.Element) -> list[Article]:
        entries = root.findall(_ATOM_ENTRY)
        articles: list[Article] = []

        for entry in entries[: self.limit]:
            title_el = entry.find(_ATOM_TITLE)
            title = (title_el.text or "(no title)").strip() if title_el is not None else "(no title)"

            # Atom links are an array of <link> elements with ``rel`` attributes.
            # The one we want is ``rel="alternate"``; if missing, use any <link>.
            url = ""
            for link in entry.findall(_ATOM_LINK):
                rel = link.get("rel", "alternate")
                href = link.get("href", "")
                if rel == "alternate" and href:
                    url = href
                    break

            articles.append(Article(title=title, url=url, source=self.source_name, score=0))

        return articles