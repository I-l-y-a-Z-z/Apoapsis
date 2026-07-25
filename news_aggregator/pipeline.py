"""
``WatchPipeline`` — continuous fetch → dedup → diff → persist → output loop.

Wraps the existing ``NewsAggregator`` and ``SeenState`` into a persistent
loop that only surfaces *new* articles (not seen in previous runs).
"""

from __future__ import annotations

import logging
import signal
import sys
import time
from datetime import datetime, timezone
from typing import NoReturn

from .aggregator import NewsAggregator, print_articles
from .extractors import Article
from .state import SeenState
from .classifier import ArticleClassifier


class WatchPipeline:
    """
    Orchestrates the continuous news ingestion cycle.

    Usage::

        pipeline = WatchPipeline(sources, state_file="data/seen.json", interval=300)
        pipeline.run_forever()
    """

    def __init__(
        self,
        sources: list,
        state_file: str = "data/seen.json",
        interval: int = 300,
    ) -> None:
        self.sources = sources
        self.interval = interval
        self.state = SeenState(state_file)
        self.classifier = ArticleClassifier()
        self._running = True
        self.log = logging.getLogger(self.__class__.__name__)

        # Trap SIGINT/SIGTERM for graceful shutdown
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run_once(self) -> list[Article]:
        """
        Execute a single fetch → dedup → diff → persist cycle.

        Automatically prunes entries older than 1 day before checking
        for new articles, keeping the state file small over time.
        """
        self.state.load()
        self.state.prune(max_age_days=1)

        aggregator = NewsAggregator()
        for source in self.sources:
            aggregator.add_source(source)

        all_articles = aggregator.run()

        # Filter to articles never seen before
        new_articles = [a for a in all_articles if self.state.is_new(a)]

        if new_articles:
            # 🚀 NEW: Classify articles before saving them
            new_articles = self.classifier.process_batch(new_articles)
            
            self.state.add_batch(new_articles)
            self.log.info(
                "→ %d new article(s) (now tracking %d total)",
                len(new_articles),
                self.state.size,
            )
        else:
            self.log.info("→ No new articles (tracking %d total)", self.state.size)

        return new_articles

    def run_forever(self) -> NoReturn:
        """
        Run the ingestion loop indefinitely.

        Each cycle:
          1. Fetch all sources concurrently.
          2. Deduplicate within the run.
          3. Diff against seen-state → keep only new articles.
          4. Print new articles.
          5. Persist state.
          6. Sleep *interval* seconds.

        Ctrl+C triggers a graceful shutdown on the next cycle boundary.
        """
        self.log.info(
            "Watch mode started — polling %d sources every %ds",
            len(self.sources),
            self.interval,
        )
        self.log.info("State file: %s", self.state.path.resolve())

        # First run immediately
        cycle = 0
        while self._running:
            cycle += 1
            self.log.debug("--- Cycle %d ---", cycle)

            start = time.monotonic()
            new_articles = self.run_once()
            elapsed = time.monotonic() - start

            if new_articles:
                print_articles(new_articles)
                print(
                    f"  ⏱  Cycle {cycle} completed in {elapsed:.1f}s — "
                    f"{len(new_articles)} new, {self.state.size} tracked\n"
                )
            else:
                print(
                    f"  ⏱  [{datetime.now(timezone.utc).strftime('%H:%M:%S')}] "
                    f"Cycle {cycle} — no new articles "
                    f"({self.state.size} tracked, {elapsed:.1f}s)"
                )

            if self._running and self.interval > 0:
                # Don't sleep if the fetch took longer than the interval
                remaining = self.interval - elapsed
                if remaining > 0:
                    self._sleep(remaining)

        self._shutdown()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _sleep(self, seconds: float) -> None:
        """Sleep in short intervals so we notice SIGINT promptly."""
        for _ in range(int(seconds)):
            if not self._running:
                break
            time.sleep(1)

    def _handle_signal(self, signum: int, _frame) -> None:  # type: ignore[no-untyped-def]
        self.log.info("Received signal %d — shutting down gracefully…", signum)
        self._running = False

    def _shutdown(self) -> None:
        """Final cleanup before exit."""
        self.state.save()
        self.log.info("Shutdown complete. %d articles tracked.", self.state.size)
        sys.exit(0)