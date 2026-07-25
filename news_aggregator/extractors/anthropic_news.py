"""
Anthropic News extractor — HTML scraper for anthropic.com/news.

Anthropic's website is a Next.js app backed by Sanity CMS.  There is no
public RSS feed.  This extractor fetches the /news listing page and parses
article slugs and titles out of the rendered HTML.

Design notes:
  * The listing page renders <a href="/news/<slug>"> anchors that embed the
    article title inline in their text content.  No JavaScript execution or
    per-article requests are required.
  * Titles are extracted from the *first* non-empty match per slug to avoid
    duplicate articles (the same slug can appear more than once in the markup
    with different surrounding context, e.g. a hero card and a list row).
  * Should the page structure change, _parse() returns an empty list and the
    extractor logs a warning rather than crashing the pipeline.
"""

from __future__ import annotations

import re
from collections import defaultdict

from ..extractors import Article, SourceExtractor

_BASE_URL = "https://www.anthropic.com"
_NEWS_URL = f"{_BASE_URL}/news"

# Match <a href="/news/<slug>">…content…</a>.  The slug must be at least two
# characters long to reject bare "/news" links.
_ANCHOR_RE = re.compile(
    r'<a\s[^>]*href="(/news/[^"/]{2,})"[^>]*>(.*?)</a>',
    re.DOTALL,
)

# Strip every HTML tag and normalise whitespace.
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")

# Patterns to strip from extracted text before using it as a title.
# Anthropic's listing page produces anchors in two layouts:
#
#   list-row : "{Date} {Category} {Title}"
#               e.g. "Jul 24, 2026 Product Introducing Claude Opus 5"
#
#   hero-card: "{Category} {Date} {Title}. {Blurb}"
#               e.g. "Announcements Jun 30, 2026 Redeploying Fable 5 Fable 5 returns…"
#              OR   "{Title} {Category} {Date} {Blurb}"
#               e.g. "Introducing Claude Opus 5 Product Jul 24, 2026 Opus 5 is…"
#
# This regex strips any leading permutation of optional date + optional category.
_DATE_FRAG = (
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
    r"\s+\d{1,2},\s+\d{4}"
)
_CAT_FRAG = (
    r"Product|Announcements?|Research|Case Study|Economic Research|"
    r"Safety|Policy|Company|News"
)
_NOISE_RE = re.compile(
    rf"^(?:(?:{_CAT_FRAG})\s+)?(?:{_DATE_FRAG}\s+)?(?:(?:{_CAT_FRAG})\s+)?",
    re.IGNORECASE,
)

# Sentence boundary: a period followed by a capital letter signals the start
# of a summary blurb appended after the title in hero-card anchors.
_SUMMARY_SEP_RE = re.compile(r"\.\s+[A-Z]")


def _clean_title(raw: str) -> str:
    """Strip HTML tags, collapse whitespace, remove category/date noise."""
    text = _TAG_RE.sub(" ", raw)
    text = _WS_RE.sub(" ", text).strip()
    # Unescape the most common HTML entities found on this page.
    text = text.replace("&#x27;", "'").replace("&amp;", "&").replace("&quot;", '"')
    # Strip leading date + category label noise (various orderings).
    text = _NOISE_RE.sub("", text).strip()
    # Truncate at the first sentence boundary (". " followed by a capital)
    # to remove summary blurbs that certain card layouts append after the title.
    m = _SUMMARY_SEP_RE.search(text)
    if m:
        text = text[: m.start() + 1].strip()  # keep the period, drop the blurb
    # For blurbs without a period separator the blurb often begins by repeating
    # a distinctive word from the title (e.g. "Redeploying Fable 5 Fable 5 returns…"
    # or "Introducing Claude Sonnet 5 Sonnet 5 delivers…").
    # The pattern is: title ends, then the blurb opens with a word already in
    # the title.  We find the SECOND occurrence of that word and cut there.
    # Only trigger on longer words (5+ chars) to avoid false positives.
    dup = re.search(r"\b([A-Za-z]{5,})\b(.{0,4}\1\b)", text)
    if dup and dup.start() > 4:
        # Cut at the start of the second occurrence (start of capturing group 2's word)
        second_start = dup.start(2) + len(dup.group(2)) - len(dup.group(1))
        text = text[:second_start].strip().rstrip(".,;:")
    return text or "(no title)"


class AnthropicNewsExtractor(SourceExtractor):
    """
    Scrapes the Anthropic News listing page for the latest announcements.

    Anthropic publishes product news, research posts, and policy statements at
    https://www.anthropic.com/news.  Because no RSS or JSON API is available,
    this extractor parses the rendered HTML to extract article slugs and
    titles.

    Score is always 0 (editorial source; no community voting).
    """

    source_name = "Anthropic"
    _URL = _NEWS_URL

    def fetch(self) -> list[Article]:
        self.log.info("Fetching latest %d posts from %s …", self.limit, self.source_name)

        response = self._get(self._URL)
        articles = self._parse(response.text)

        self.log.info("  v %d articles retrieved", len(articles))
        return articles

    def _parse(self, html: str) -> list[Article]:
        # Collect all candidate titles per slug, then pick the shortest one.
        # The listing page embeds each article twice: once in a hero card (title
        # + full summary blurb fused into one text node) and once in a list row
        # (title only).  The shortest clean text is always the bare title.
        slug_candidates: dict[str, list[str]] = defaultdict(list)

        for slug, raw_content in _ANCHOR_RE.findall(html):
            title = _clean_title(raw_content)
            if title and title != "(no title)":
                slug_candidates[slug].append(title)

        articles: list[Article] = []
        for slug, candidates in slug_candidates.items():
            title = min(candidates, key=len)
            articles.append(
                Article(
                    title=title,
                    url=f"{_BASE_URL}{slug}",
                    source=self.source_name,
                    score=0,
                    source_type="editorial",
                )
            )
            if len(articles) >= self.limit:
                break

        if not articles:
            self.log.warning(
                "%s: no articles parsed from %s — page structure may have changed.",
                self.source_name,
                self._URL,
            )

        return articles
