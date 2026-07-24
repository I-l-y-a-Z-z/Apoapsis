"""
URL and title normalisation helpers for deduplication.

Two-layer dedup strategy:
  1. **URL-normalised pass** — strip tracking params, trailing slashes,
     protocol, ``www.``.  Two articles with the same normalised URL are
     almost certainly the same link shared directly.
  2. **Title-fuzzy pass** — after URL dedup, group remaining articles by
     normalised title (lowercased, punctuation stripped, common video/news
     prefixes removed).  This catches "same story, different editorial URL"
     (e.g. the same OpenAI announcement on TechCrunch, The Verge, and Ars).
"""

from __future__ import annotations

import re
from urllib.parse import urlparse, urlunparse

# Tracking / analytics query params that differ per-site but point
# to the same underlying resource.
_TRACKING_PARAMS = frozenset({
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "ref",
    "source",
    "mc_cid",
    "mc_eid",
    "sc_campaign",
    "sc_channel",
    "sc_content",
    "sc_medium",
    "sc_outcome",
    "sc_geo",
    "sc_country",
})


def normalise_url(raw: str) -> str:
    """Strip tracking params, trailing slash, ``www.``, and fragment.

    Returns a canonical URL string suitable for dictionary-key dedup.
    """
    if not raw:
        return ""

    # Protocol-relative URLs (``//example.com/foo``)
    if raw.startswith("//"):
        raw = "https:" + raw

    parsed = urlparse(raw)

    # Strip tracking query params, keep everything else in original order.
    clean_pairs: list[tuple[str, str]] = []
    if parsed.query:
        for pair in parsed.query.split("&"):
            if not pair:
                continue
            # Guard against malformed key=value pairs
            parts = pair.split("=", 1)
            key = parts[0].lower()
            if key not in _TRACKING_PARAMS:
                clean_pairs.append((parts[0], parts[1] if len(parts) > 1 else ""))

    cleaned_query = "&".join(f"{k}={v}" for k, v in clean_pairs) if clean_pairs else ""

    # Strip trailing slash (except root)
    path = parsed.path.rstrip("/") if parsed.path != "/" else "/"

    return urlunparse((
        parsed.scheme,
        parsed.netloc.lower().removeprefix("www."),
        path,
        parsed.params,
        cleaned_query,
        "",  # strip fragment — fragments never affect content identity
    ))


# Common editorial prefixes that differ across sites but precede
# variants of the same story title.
_TITLE_PREFIXES = re.compile(
    r"^(watch|video|breaking|exclusive|live|update|report|review)\s*[:\-–—]\s*",
    re.IGNORECASE,
)


def normalise_title(raw: str) -> str:
    """Lowercase, strip common prefixes, remove punctuation,
    collapse whitespace.

    The resulting string can be compared for fuzzy dedup.
    """
    t = raw.lower().strip()
    t = _TITLE_PREFIXES.sub("", t)
    t = re.sub(r"[^a-z0-9\s]", "", t)
    return re.sub(r"\s+", " ", t).strip()