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
    # ---- Editorial RSS sources (Tier 1 — pure RSS 2.0) ----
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
    SourceConfig(
        name="Ars Technica",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Ars Technica",
            "feed_url": "https://feeds.arstechnica.com/arstechnica/index",
            "feed_type": "rss",
        },
        domain="feeds.arstechnica.com",
        limit=5,
    ),
    SourceConfig(
        name="The Verge",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "The Verge",
            "feed_url": "https://www.theverge.com/rss/index.xml",
            # Atom feed; no feed_type so auto-detection picks it up
        },
        domain="theverge.com",
        limit=5,
    ),
    # BleepingComputer — blocked at network level (403). Skipped until
    # a proxy or OAuth path is available.
    # SourceConfig(
    #     name="BleepingComputer",
    #     source_type=SourceType.EDITORIAL,
    #     extractor_cls="rss.GenericRSSExtractor",
    #     extractor_kwargs={
    #         "name": "BleepingComputer",
    #         "feed_url": "https://www.bleepingcomputer.com/feed/",
    #         "feed_type": "rss",
    #     },
    #     domain="bleepingcomputer.com",
    #     limit=5,
    # ),
    SourceConfig(
        name="VentureBeat",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "VentureBeat",
            "feed_url": "https://venturebeat.com/feed/",
            "feed_type": "rss",
        },
        domain="venturebeat.com",
        limit=5,
    ),
    SourceConfig(
        name="The Register",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "The Register",
            "feed_url": "https://www.theregister.com/headlines.rss",
            "feed_type": "rss",
        },
        domain="theregister.com",
        limit=5,
    ),
    SourceConfig(
        name="Tom's Hardware",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Tom's Hardware",
            "feed_url": "https://www.tomshardware.com/feeds/all",
            "feed_type": "rss",
        },
        domain="tomshardware.com",
        limit=5,
    ),
    SourceConfig(
        name="Wired",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Wired",
            "feed_url": "https://www.wired.com/feed/rss",
            "feed_type": "rss",
        },
        domain="wired.com",
        limit=5,
    ),
    SourceConfig(
        name="Slashdot",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Slashdot",
            "feed_url": "https://rss.slashdot.org/Slashdot/slashdotMain",
            # No feed_type — auto-detection handles RDF/RSS 1.0
        },
        domain="rss.slashdot.org",
        limit=5,
    ),
    SourceConfig(
        name="ZDNet",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "ZDNet",
            "feed_url": "https://www.zdnet.com/news/rss.xml",
            "feed_type": "rss",
        },
        domain="zdnet.com",
        limit=5,
    ),
    SourceConfig(
        name="Dev.to",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Dev.to",
            "feed_url": "https://dev.to/feed",
            "feed_type": "rss",
        },
        domain="dev.to",
        limit=5,
    ),
    SourceConfig(
        name="MIT Technology Review",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "MIT Technology Review",
            "feed_url": "https://www.technologyreview.com/feed/",
            "feed_type": "rss",
        },
        domain="technologyreview.com",
        limit=5,
    ),
    SourceConfig(
        name="Dark Reading",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Dark Reading",
            "feed_url": "https://www.darkreading.com/rss.xml",
            "feed_type": "rss",
        },
        domain="darkreading.com",
        limit=5,
    ),
    SourceConfig(
        name="IEEE Spectrum",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "IEEE Spectrum",
            "feed_url": "https://spectrum.ieee.org/customfeeds/feed/all-topics/rss",
            "feed_type": "rss",
        },
        domain="spectrum.ieee.org",
        limit=5,
    ),
    SourceConfig(
        name="The Next Web",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "The Next Web",
            "feed_url": "https://thenextweb.com/feed/",
            "feed_type": "rss",
        },
        domain="thenextweb.com",
        limit=5,
    ),
    SourceConfig(
        name="Product Hunt",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Product Hunt",
            "feed_url": "https://www.producthunt.com/feed",
            # No feed_type — let auto-detection handle it (it's Atom)
        },
        domain="producthunt.com",
        limit=5,
    ),
    # ---- Engineering / company blogs (Tier 2) ----
    SourceConfig(
        name="Cloudflare Blog",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Cloudflare Blog",
            "feed_url": "https://blog.cloudflare.com/rss/",
            "feed_type": "rss",
        },
        domain="blog.cloudflare.com",
        limit=5,
    ),
    SourceConfig(
        name="AWS Architecture Blog",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "AWS Architecture Blog",
            "feed_url": "https://aws.amazon.com/blogs/architecture/feed/",
            "feed_type": "rss",
        },
        domain="aws.amazon.com",
        limit=5,
    ),
    SourceConfig(
        name="Meta Engineering",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Meta Engineering",
            "feed_url": "https://engineering.fb.com/feed/",
            "feed_type": "rss",
        },
        domain="engineering.fb.com",
        limit=5,
    ),
    SourceConfig(
        name="Netflix Tech Blog",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Netflix Tech Blog",
            "feed_url": "https://netflixtechblog.com/feed",
            "feed_type": "rss",
        },
        domain="netflixtechblog.com",
        limit=5,
    ),
    SourceConfig(
        name="OpenAI Blog",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "OpenAI Blog",
            "feed_url": "https://openai.com/news/rss.xml",
            "feed_type": "rss",
        },
        domain="openai.com",
        limit=5,
    ),
    SourceConfig(
        name="Google Research",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Google Research",
            "feed_url": "https://research.google/blog/rss/",
            "feed_type": "rss",
        },
        domain="research.google",
        limit=5,
    ),
    SourceConfig(
        name="Stripe Engineering",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Stripe Engineering",
            "feed_url": "https://stripe.com/blog/feed.rss",
            "feed_type": "rss",
        },
        domain="stripe.com",
        limit=5,
    ),
    # Anthropic — no public RSS feed (Next.js app, no /rss.xml or /feed.xml).
    # SourceConfig(
    #     name="Anthropic News",
    #     source_type=SourceType.EDITORIAL,
    #     extractor_cls="rss.GenericRSSExtractor",
    #     extractor_kwargs={
    #         "name": "Anthropic News",
    #         "feed_url": "https://www.anthropic.com/news/rss.xml",
    #     },
    #     domain="anthropic.com",
    #     limit=5,
    # ),
    # Uber Engineering — no public RSS feed (406 on every pattern tried).
    # SourceConfig(
    #     name="Uber Engineering",
    #     source_type=SourceType.EDITORIAL,
    #     extractor_cls="rss.GenericRSSExtractor",
    #     extractor_kwargs={
    #         "name": "Uber Engineering",
    #         "feed_url": "https://www.uber.com/en-US/blog/engineering/feed/",
    #     },
    #     domain="uber.com",
    #     limit=5,
    # ),
    # ---- Medium (per-tag RSS feeds) ----
    SourceConfig(
        name="Medium / AI",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Medium / AI",
            "feed_url": "https://medium.com/feed/tag/artificial-intelligence",
        },
        domain="medium.com",
        limit=5,
    ),
    SourceConfig(
        name="Medium / ML",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Medium / ML",
            "feed_url": "https://medium.com/feed/tag/machine-learning",
        },
        domain="medium.com",
        limit=5,
    ),
    SourceConfig(
        name="Medium / Programming",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Medium / Programming",
            "feed_url": "https://medium.com/feed/tag/programming",
        },
        domain="medium.com",
        limit=5,
    ),
    SourceConfig(
        name="Medium / Tech",
        source_type=SourceType.EDITORIAL,
        extractor_cls="rss.GenericRSSExtractor",
        extractor_kwargs={
            "name": "Medium / Tech",
            "feed_url": "https://medium.com/feed/tag/technology",
        },
        domain="medium.com",
        limit=5,
    ),
    # ---- ArXiv (research papers with LaTeX stripping) ----
    SourceConfig(
        name="ArXiv cs.AI",
        source_type=SourceType.EDITORIAL,
        extractor_cls="arxiv.ArxivExtractor",
        extractor_kwargs={
            "categories": ["cs.AI"],
        },
        domain="arxiv.org",
        limit=5,
    ),
    SourceConfig(
        name="ArXiv cs.LG",
        source_type=SourceType.EDITORIAL,
        extractor_cls="arxiv.ArxivExtractor",
        extractor_kwargs={
            "categories": ["cs.LG"],
        },
        domain="arxiv.org",
        limit=5,
    ),
    SourceConfig(
        name="ArXiv cs.CL",
        source_type=SourceType.EDITORIAL,
        extractor_cls="arxiv.ArxivExtractor",
        extractor_kwargs={
            "categories": ["cs.CL"],
        },
        domain="arxiv.org",
        limit=5,
    ),
    # Papers With Code — RSS feed discontinued (all URLs return HTML).
    # Consider their JSON API in a future phase.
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