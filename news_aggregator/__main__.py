"""
Entry point — run with ``python -m news_aggregator``.

CLI usage::

    python -m news_aggregator                    # single run (default)
    python -m news_aggregator --watch             # continuous loop
    python -m news_aggregator --watch --interval 600
    python -m news_aggregator --sources           # list registered sources
    python -m news_aggregator --stats             # show seen-state stats
"""

from __future__ import annotations

import argparse
import sys

from news_aggregator.aggregator import NewsAggregator, print_articles
from news_aggregator.config import SOURCE_REGISTRY, build_sources
from news_aggregator.pipeline import WatchPipeline
from news_aggregator.state import SeenState


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Tech News Aggregator — fetch and normalise news from 31+ sources.",
    )
    parser.add_argument(
        "--sources",
        action="store_true",
        help="List all registered sources and exit.",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Show seen-state statistics and exit.",
    )
    parser.add_argument(
        "--state-file",
        default="data/seen.json",
        help="Path to the seen-state JSON file (default: data/seen.json).",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Run in continuous watch mode (poll sources on an interval).",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Run a quick smoke test on Hacker News limiting to 3 articles.",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=300,
        help="Polling interval in seconds (default: 300, used with --watch).",
    )
    return parser


def _list_sources() -> None:
    """Print all registered sources grouped by type."""
    voting = [c for c in SOURCE_REGISTRY if c.source_type.value == "voting"]
    editorial = [c for c in SOURCE_REGISTRY if c.source_type.value == "editorial"]

    print(f"\n  Registered sources ({len(SOURCE_REGISTRY)} total):\n")
    print(f"  Voting ({len(voting)}):")
    for cfg in voting:
        print(f"    {cfg.name:35s}  {cfg.extractor_cls}")
    print(f"\n  Editorial ({len(editorial)}):")
    for cfg in editorial:
        print(f"    {cfg.name:35s}  {cfg.extractor_cls}")
    print()


def _show_stats(state_file: str) -> None:
    """Print seen-state statistics."""
    state = SeenState(state_file)
    state.load()
    stats = state.stats()

    print(f"\n  Seen-state file: {state_file}")
    print(f"  Articles tracked: {stats['total']:,}")
    print(f"  Last updated:     {stats['last_updated'] or 'never'}")
    print()


def _run_single() -> None:
    """Single-shot fetch → dedup → print."""
    sources = build_sources()
    aggregator = NewsAggregator()
    for s in sources:
        aggregator.add_source(s)
    articles = aggregator.run()
    print_articles(articles)


def _run_watch(
    state_file: str,
    interval: int,
) -> None:
    """Continuous watch mode."""
    sources = build_sources()
    pipeline = WatchPipeline(
        sources=sources,
        state_file=state_file,
        interval=interval,
    )
    pipeline.run_forever()


def main() -> None:
    parser = _build_arg_parser()
    args = parser.parse_args()

    if args.sources:
        _list_sources()
        return

    if args.stats:
        _show_stats(args.state_file)
        return

    if args.smoke_test:
        from news_aggregator.config import SourceConfig, SourceType
        from news_aggregator.pipeline import WatchPipeline
        # Mock minimal source list
        test_source = SourceConfig(
            name="Hacker News (Test)",
            source_type=SourceType.VOTING,
            extractor_cls="hn_firebase.HackerNewsExtractor",
            domain="hacker-news.firebaseio.com",
            limit=3,
        )
        # Create pipeline with just this one source
        from news_aggregator.config import _resolve_extractor
        klass = _resolve_extractor(test_source.extractor_cls)
        instance = klass(limit=3, timeout=10)
        
        print("Running quick smoke test with live classification...")
        import os, tempfile
        tmpfile = os.path.join(tempfile.gettempdir(), "test_seen_smoke.json")
        if os.path.exists(tmpfile):
            os.remove(tmpfile)
        pipeline = WatchPipeline(sources=[instance], state_file=tmpfile, interval=10)
        articles = pipeline.run_once()
        from news_aggregator.aggregator import print_articles
        print_articles(articles)
        return

    if args.watch:
        _run_watch(state_file=args.state_file, interval=args.interval)
    else:
        _run_single()


if __name__ == "__main__":
    main()