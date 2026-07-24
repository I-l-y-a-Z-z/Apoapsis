"""
Entry point — run with ``python -m news_aggregator``.

Phase B: config-driven source registry.  New sources are added in
``config.py``, not here.
"""

from __future__ import annotations

from news_aggregator.aggregator import NewsAggregator, print_articles
from news_aggregator.config import build_sources


def main() -> None:
    sources = build_sources()
    aggregator = NewsAggregator()
    for source in sources:
        aggregator.add_source(source)

    articles = aggregator.run()
    print_articles(articles)


if __name__ == "__main__":
    main()