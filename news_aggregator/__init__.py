"""
Automated Tech News Aggregator.

Fetch and normalize news from multiple sources into a unified format.
"""

from __future__ import annotations

from .aggregator import NewsAggregator
from .extractors import SourceExtractor

__all__ = ["NewsAggregator", "SourceExtractor"]