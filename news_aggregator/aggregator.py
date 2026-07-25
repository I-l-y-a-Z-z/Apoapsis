"""
``NewsAggregator`` — concurrent, rate-limited, deduplicating orchestrator.

Runs all registered extractors in parallel, normalises URLs, deduplicates
across sources, and renders the final output.
"""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace

import requests

from .dedup import normalise_title, normalise_url
from .extractors import Article, SourceExtractor


# ---------------------------------------------------------------------------
# Rate limiter — per-domain concurrency + minimum interval between requests
# ---------------------------------------------------------------------------


class RateLimiter:
    """
    Per-domain rate limiter — ensures requests to the same domain are
    spaced at least *min_interval* seconds apart.

    Uses a **next-available timestamp** that is bumped by *min_interval*
    each time a request acquires a slot.  Subsequent requests to the same
    domain wait until that timestamp, regardless of concurrency.

    Defaults to **1 request per domain every 3 seconds** — conservative
    enough to avoid 429s from Medium, Netflix, and other rate-limited
    feeds while still completing all 31 sources in ~15s.
    """

    def __init__(self, min_interval: float = 3.0) -> None:
        self._interval = min_interval
        self._next_at: dict[str, float] = {}  # domain → earliest next acquire
        self._lock = threading.Lock()

    def acquire(self, domain: str) -> None:
        """Block until the minimum interval since the last request to *domain*."""
        if self._interval <= 0:
            return

        with self._lock:
            now = time.monotonic()
            next_ok = self._next_at.get(domain, 0.0)
            if now < next_ok:
                wait = next_ok - now
            else:
                wait = 0.0
            # Bump the window: if we're past the window, start fresh from now
            self._next_at[domain] = max(next_ok, now) + self._interval

        if wait > 0:
            time.sleep(wait)

    def release(self, domain: str) -> None:
        """No-op — timing is tracked on the acquire side."""
        pass


# ---------------------------------------------------------------------------
# News aggregator
# ---------------------------------------------------------------------------


class NewsAggregator:
    """
    Orchestrates all registered ``SourceExtractor`` instances.

    - Fetches all sources **concurrently** via a thread pool.
    - **Rate-limits** per-domain HTTP concurrency.
    - **Deduplicates** by normalised URL, then by fuzzy title match.
    - Logs and skips failed sources so one outage never affects the rest.
    """

    def __init__(self, max_workers: int = 0) -> None:
        self._sources: list[SourceExtractor] = []
        self._max_workers = max_workers or None  # None → Python default
        self.log = logging.getLogger(self.__class__.__name__)

    def add_source(self, extractor: SourceExtractor) -> "NewsAggregator":
        """Register an extractor. Supports method chaining."""
        self._sources.append(extractor)
        return self

    def run(self) -> list[Article]:
        """
        Execute all extractors, deduplicate, and return a flat list of
        ``Article`` objects.

        Articles from editorial sources (RSS, no voting) have ``score=0``
        and ``source_type="editorial"`` — the display layer can hide the
        score column for these.
        """
        rate_limiter = RateLimiter()
        all_articles: list[Article] = []

        with ThreadPoolExecutor(max_workers=self._max_workers) as pool:
            futures = {
                pool.submit(self._fetch_one, extractor, rate_limiter): extractor.source_name
                for extractor in self._sources
            }

            for future in as_completed(futures):
                name = futures[future]
                try:
                    articles = future.result()
                    all_articles.extend(articles)
                except Exception:  # noqa: BLE001
                    self.log.exception("Unhandled error from %s — skipping.", name)

        # Normalise URLs
        normalised: list[Article] = []
        for article in all_articles:
            normalised.append(replace(article, normalised_url=normalise_url(article.url)))

        return self._deduplicate(normalised)

    # ------------------------------------------------------------------
    # Per-source runner (runs in a worker thread)
    # ------------------------------------------------------------------

    @staticmethod
    def _fetch_one(extractor: SourceExtractor, rate_limiter: RateLimiter) -> list[Article]:
        """
        Inject the shared ``rate_limiter`` into the extractor and call
        ``fetch()``.  Never raises — returns ``[]`` on failure so the
        collector never needs per-source error handling.
        """
        extractor.rate_limiter = rate_limiter
        try:
            return extractor.fetch()
        except requests.exceptions.HTTPError as exc:
            code = exc.response.status_code if exc.response is not None else "???"
            extractor.log.error(
                "[%s] HTTP %s — skipping.", extractor.source_name, code
            )
        except requests.exceptions.ConnectionError:
            extractor.log.error(
                "[%s] Connection failed — skipping.", extractor.source_name
            )
        except requests.exceptions.Timeout:
            extractor.log.error(
                "[%s] Timed out after %ds — skipping.",
                extractor.source_name,
                extractor.timeout,
            )
        except Exception:  # noqa: BLE001
            extractor.log.exception(
                "[%s] Unexpected error — skipping.", extractor.source_name
            )
        return []

    # ------------------------------------------------------------------
    # Two-layer deduplication
    # ------------------------------------------------------------------

    @staticmethod
    def _deduplicate(articles: list[Article]) -> list[Article]:
        """
        Remove duplicates in two passes:

        1. **URL-normalised pass** — same canonical URL → keep highest score.
        2. **Title-fuzzy pass** — same story across different editorial sites
           → keep highest score.
        """
        # Pass 1 — exact URL dedup
        seen_urls: dict[str, Article] = {}
        for article in articles:
            key = article.normalised_url
            if key not in seen_urls or article.score > seen_urls[key].score:
                seen_urls[key] = article

        # Pass 2 — fuzzy title dedup (catches cross-site duplicates)
        seen_titles: dict[str, Article] = {}
        for article in seen_urls.values():
            key = normalise_title(article.title)
            if key not in seen_titles or article.score > seen_titles[key].score:
                seen_titles[key] = article

        return list(seen_titles.values())


# ---------------------------------------------------------------------------
# Pretty printer  (accepts ``Article`` objects, not raw dicts)
# ---------------------------------------------------------------------------


def _format_score(article: Article) -> str:
    """Return a human-readable score string respecting ``source_type``."""
    if article.source_type == "editorial":
        return "    —"
    if article.score >= 1000:
        return f"{article.score / 1000:.1f}k"
    return f"{article.score:>5,}"


def print_articles(articles: list[Article]) -> None:
    """Render aggregated articles as a clean, aligned terminal table."""

    if not articles:
        print("\\n  No articles retrieved.\\n")
        return

    TITLE_MAX = 72

    title_w = min(max(len(a.title) for a in articles), TITLE_MAX)
    source_w = max(len(a.source) for a in articles)
    num_sources = len({a.source for a in articles})
    cat_w = 12

    bar = f"{'─' * 4}  {'─' * cat_w}  {'─' * title_w}  {'─' * source_w}  {'─' * 7}"
    header = f"{'#':>4}  {'Category':<{cat_w}}  {'Title':<{title_w}}  {'Source':<{source_w}}  {'Score':>7}"

    print()
    print("  ╔══ Tech News Feed ══╗")
    print()
    print(header)
    print(bar)

    for idx, article in enumerate(articles, start=1):
        title = article.title
        if len(title) > title_w:
            title = title[: title_w - 1] + "…"

        cat = article.category.upper() if getattr(article, "category", None) else "—"
        if cat == "BREAKING":
            cat = f"🚨 {cat}"
        elif cat == "POST":
            cat = f"📌 {cat}"
            
        print(
            f"{idx:>4}  {cat:<{cat_w}}  {title:<{title_w}}  {article.source:<{source_w}}  "
            f"{_format_score(article)}"
        )

    print(bar)
    print(
        f"\\n  {len(articles)} articles aggregated from "
        f"{num_sources} source(s).\\n"
    )