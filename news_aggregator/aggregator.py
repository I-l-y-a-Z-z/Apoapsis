"""
``NewsAggregator`` — orchestrates all registered extractors and renders output.
"""

from __future__ import annotations

import logging

import requests

from .extractors import Article, SourceExtractor


class NewsAggregator:
    """
    Runs every registered ``SourceExtractor``, collects ``Article`` objects,
    and returns a standardized flat list of dicts.

    **Extending the pipeline** — the only change required to add a new source::

        aggregator.add_source(MyNewExtractor(...))

    Errors from individual extractors are logged and skipped so one failing
    source never prevents results from the others.
    """

    def __init__(self) -> None:
        self._sources: list[SourceExtractor] = []
        self.log = logging.getLogger(self.__class__.__name__)

    def add_source(self, extractor: SourceExtractor) -> "NewsAggregator":
        """Register an extractor. Supports method chaining."""
        self._sources.append(extractor)
        return self

    def run(self) -> list[dict]:
        """
        Execute all extractors and return normalized articles as plain dicts.

        Each dict is guaranteed to contain exactly:
            ``title``, ``url``, ``source``, ``score``
        """
        all_articles: list[Article] = []

        for extractor in self._sources:
            try:
                articles = extractor.fetch()
                all_articles.extend(articles)

            except requests.exceptions.HTTPError as exc:
                self.log.error(
                    "HTTP %s error from %s — skipping. (%s)",
                    exc.response.status_code if exc.response is not None else "???",
                    extractor.source_name,
                    exc,
                )
            except requests.exceptions.ConnectionError:
                self.log.error(
                    "Connection failed for %s. Check network / DNS.",
                    extractor.source_name,
                )
            except requests.exceptions.Timeout:
                self.log.error(
                    "%s timed out after %ds. Increase timeout if needed.",
                    extractor.source_name,
                    extractor.timeout,
                )
            except Exception as exc:  # noqa: BLE001
                # Intentional broad catch at the pipeline boundary so one broken
                # extractor can never crash the aggregator.
                self.log.error(
                    "Unexpected error from %s: %r",
                    extractor.source_name,
                    exc,
                )

        return [article.to_dict() for article in all_articles]


# ---------------------------------------------------------------------------
# Pretty printer
# ---------------------------------------------------------------------------


def print_articles(articles: list[dict]) -> None:
    """Render aggregated articles as a clean, aligned terminal table."""

    if not articles:
        print("\n  No articles retrieved.\n")
        return

    TITLE_MAX = 72  # cap long titles so the table stays readable

    title_w = min(max(len(a["title"]) for a in articles), TITLE_MAX)
    source_w = max(len(a["source"]) for a in articles)
    num_sources = len({a["source"] for a in articles})

    bar = f"{'─' * 4}  {'─' * title_w}  {'─' * source_w}  {'─' * 7}"
    header = f"{'#':>4}  {'Title':<{title_w}}  {'Source':<{source_w}}  {'Score':>7}"

    print()
    print("  ╔══ Tech News Feed ══╗")
    print()
    print(header)
    print(bar)

    for idx, article in enumerate(articles, start=1):
        title = article["title"]
        if len(title) > title_w:
            title = title[: title_w - 1] + "…"

        print(
            f"{idx:>4}  {title:<{title_w}}  {article['source']:<{source_w}}  "
            f"{article['score']:>7,}"
        )

    print(bar)
    print(
        f"\n  {len(articles)} articles aggregated from "
        f"{num_sources} source(s).\n"
    )