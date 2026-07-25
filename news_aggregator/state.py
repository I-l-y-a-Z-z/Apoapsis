"""
Cross-run seen-state persistence.

Tracks which articles have already been ingested using a JSON file keyed
on ``normalised_url``.  Each entry records when the article was first seen
and reserves a ``category`` slot for the future LLM classifier.

Thread-safe for the single-threaded pipeline loop (load → check → update → save
all happen on the main thread between fetch cycles).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from .extractors import Article


# Type alias for the on-disk structure:
#   {normalised_url: {"first_seen": "ISO-8601", "category": null | str}}
_StateDict = dict[str, dict[str, object]]


class SeenState:
    """
    Lightweight JSON-backed store of previously seen articles.

    Usage::

        state = SeenState("data/seen.json")
        state.load()

        for article in new_articles:
            if state.is_new(article):
                process(article)

        state.add_batch(new_articles)   # marks + saves in one call
    """

    def __init__(self, path: str = "data/seen.json") -> None:
        self.path: Path = Path(path)
        self._data: _StateDict = {}
        self._dirty: bool = False
        self.log = logging.getLogger(self.__class__.__name__)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load(self) -> None:
        """Read the state file from disk.  No-op if file doesn't exist."""
        if not self.path.exists():
            self._data = {}
            self._dirty = False
            return

        try:
            raw = self.path.read_text(encoding="utf-8")
            self._data = json.loads(raw)
        except (json.JSONDecodeError, OSError) as exc:
            self.log.warning("Corrupt or unreadable state file — starting fresh: %s", exc)
            self._data = {}
        self._dirty = False

    def save(self) -> None:
        """Write the state to disk (atomic via temp-file rename)."""
        if not self._dirty:
            return

        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp.replace(self.path)
        self._dirty = False

    def is_new(self, article: Article) -> bool:
        """Return ``True`` if this article has never been seen before."""
        return article.normalised_url not in self._data

    def mark_seen(self, article: Article) -> None:
        """Record an article as seen (does **not** auto-save)."""
        key = article.normalised_url
        if key not in self._data:
            self._data[key] = {
                "first_seen": datetime.now(timezone.utc).isoformat(),
                "category": article.category,
            }
            self._dirty = True

    def add_batch(self, articles: list[Article]) -> None:
        """Mark all *articles* as seen and persist in a single write."""
        now = datetime.now(timezone.utc).isoformat()
        for article in articles:
            key = article.normalised_url
            if key not in self._data:
                self._data[key] = {
                    "first_seen": now,
                    "category": article.category,
                }
        self._dirty = True
        self.save()

    def prune(self, max_age_days: int = 1) -> int:
        """Remove entries older than *max_age_days*.  Returns count removed."""
        if not self._data:
            return 0

        cutoff = datetime.now(timezone.utc).timestamp() - max_age_days * 86400
        before = len(self._data)
        to_drop: list[str] = []

        for key, entry in self._data.items():
            raw = entry.get("first_seen")
            if not raw:
                continue
            try:
                ts = datetime.fromisoformat(raw).timestamp()
                if ts < cutoff:
                    to_drop.append(key)
            except (ValueError, TypeError):
                to_drop.append(key)

        for key in to_drop:
            del self._data[key]

        if to_drop:
            self._dirty = True
            self.log.info("Pruned %d stale entries (kept %d)", len(to_drop), len(self._data))

        return before - len(self._data)

    def stats(self) -> dict:
        """Return summary statistics about the seen-state store."""
        total = len(self._data)
        if total == 0:
            return {"total": 0, "last_updated": None}

        # Find the most recent ``first_seen`` timestamp
        newest: str | None = None
        for entry in self._data.values():
            ts = entry.get("first_seen")
            if ts and (newest is None or ts > newest):
                newest = ts

        return {
            "total": total,
            "last_updated": newest,
        }

    @property
    def size(self) -> int:
        return len(self._data)