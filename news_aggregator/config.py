"""
Source configuration registry.

Declarative definitions for all news sources.  Adding a new RSS source
means adding one ``SourceConfig`` entry — no class, no import, no
``main()`` edit required.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .extractors import SourceExtractor


class SourceType(Enum):
    """Categorises how ``Article.score`` should be interpreted."""

    VOTING = "voting"
    """Scores are community upvotes — comparable within this source only."""

    EDITORIAL = "editorial"
    """Scores are meaningless (e.g. RSS feeds). Always displayed as ``—``."""


@dataclass
class SourceConfig:
    """Declarative configuration for a single news source.

    Attributes:
        name: Display name (appears in the ``source`` field of each Article).
        source_type: ``VOTING`` (community votes) or ``EDITORIAL`` (RSS).
        extractor_cls: A ``SourceExtractor`` subclass to instantiate.
        extractor_kwargs: Keyword arguments forwarded to the extractor
            constructor (e.g. ``{"feed_url": "...", "feed_type": "rss"}``).
        limit: Max articles per source.
        timeout: HTTP timeout in seconds.
        domain: Domain for rate-limiting. If empty, auto-derived from the
            feed URL or endpoint URL after instantiation.
    """

    name: str
    source_type: SourceType
    extractor_cls: type
    extractor_kwargs: dict = field(default_factory=dict)
    limit: int = 10
    timeout: int = 10
    domain: str = ""


# ---------------------------------------------------------------------------
# Source registry — add new sources here
# ---------------------------------------------------------------------------

SOURCE_REGISTRY: list[SourceConfig] = [
    # ---- Voting sources ----
    SourceConfig(
        name="Hacker News",
        source_type=SourceType.VOTING,
        extractor_cls="hn_firebase.HackerNewsExtractor",  # resolved lazily
        domain="hacker-news.firebaseio.com",
        limit=5,
    ),
    SourceConfig(
        name="Lobste.rs",
        source_type=SourceType.VOTING,
        extractor_cls="lobsters.LobstersExtractor",
        domain="lobste.rs",
        limit=5,
    ),
    # ---- Editorial RSS sources ----
    SourceConfig(
        name="TechCrunch",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "TechCrunch",
            "feed_url": "https://techcrunch.com/feed/",
            "feed_type": "rss",
        },
        domain="techcrunch.com",
        limit=5,
    ),
]


# ---------------------------------------------------------------------------
# Lazy class resolver (avoids import-time side effects)
# ---------------------------------------------------------------------------

def _resolve_extractor(path: str) -> type:
    """Convert ``"rss.GenericRSSExtractor"`` → the actual class object."""
    import importlib

    module_name, class_name = path.rsplit(".", 1)
    module = importlib.import_module(f".extractors.{module_name}", package=__package__)
    return getattr(module, class_name)


def build_sources() -> list:
    """Instantiate all ``SourceConfig`` entries into ``SourceExtractor`` objects.

    Returns a list of extractor instances ready to be passed to
    ``NewsAggregator``.
    """
    from .extractors import SourceExtractor

    instances: list[SourceExtractor] = []
    for cfg in SOURCE_REGISTRY:
        klass = _resolve_extractor(cfg.extractor_cls)
        kwargs = dict(cfg.extractor_kwargs)
        kwargs.setdefault("limit", cfg.limit)
        kwargs.setdefault("timeout", cfg.timeout)
        instances.append(klass(**kwargs))
    return instances