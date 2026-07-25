"""
Uber Engineering blog extractor — HTML scraper for eng.uber.com.

Uber's public engineering blog lives at eng.uber.com.  The old per-category
RSS feed at uber.com/blog/san-francisco/engineering/rss/ now returns 406.
This extractor scrapes the eng.uber.com landing page, which embeds the most
recent posts as static HTML links to uber.com/blog/<slug>/, and extracts
their titles from the surrounding anchor/badge text.

Design notes:
  * Each post appears as an <a href="https://www.uber.com/blog/<slug>/"> tag
    with a badge label (BLOG, BACKEND, DATA, MOBILE, RESEARCH, …) followed
    by the title and an optional short summary.
  * We extract the title as the first sentence/phrase after stripping the
    badge and before any sentence that looks like a summary continuation.
  * Should the page structure change, _parse() returns an empty list and the
    extractor logs a warning rather than crashing the pipeline.
"""

from __future__ import annotations

import re

from ..extractors import Article, SourceExtractor

_SOURCE_URL = "https://eng.uber.com/"

# Match anchors linking to uber.com/blog/<slug>/ (not the RSS link).
_ANCHOR_RE = re.compile(
    r'<a\s[^>]*href="(https://www\.uber\.com/blog/(?!san-francisco)[^"]+)"[^>]*>'
    r"(.*?)</a>",
    re.DOTALL,
)

# Strip HTML tags.
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")

# Badge labels prefixed to link text (e.g. "BLOG", "BACKEND", "RESEARCH", …).
_BADGE_RE = re.compile(
    r"^(?:BLOG|BACKEND|DATA|MOBILE|RESEARCH|NEWS|OSS|HIRING|FRONTEND)\s+",
    re.IGNORECASE,
)


def _extract_title(raw: str) -> str:
    """
    Turn raw anchor HTML into a clean title string.

    The anchor content looks like:
        <span class="ticker-badge blog">BLOG</span> GitFarm: title — summary text

    We strip tags, collapse whitespace, remove the leading badge word, then
    take only the text up to the first em-dash separator (—) if one is
    present, since the trailing text is usually a summary snippet rather than
    the title.
    """
    text = _TAG_RE.sub(" ", raw)
    text = _WS_RE.sub(" ", text).strip()
    text = _BADGE_RE.sub("", text).strip()
    # Truncate at em-dash separator that separates title from summary blurb.
    if " — " in text:
        text = text.split(" — ", 1)[0].strip()
    return text or "(no title)"


class UberEngineeringExtractor(SourceExtractor):
    """
    Scrapes the Uber Engineering landing page for the latest blog posts.

    The eng.uber.com page is a static HTML page updated regularly with the
    latest posts from the uber.com/blog/engineering category.  Links are
    embedded in the page as plain <a> tags — no JavaScript execution required.

    Score is always 0 (editorial source; no community voting).
    """

    source_name = "Uber Engineering"
    _URL = _SOURCE_URL

    def fetch(self) -> list[Article]:
        self.log.info("Fetching latest %d posts from %s …", self.limit, self.source_name)

        response = self._get(self._URL)
        # eng.uber.com omits a charset in Content-Type, causing requests to
        # default to ISO-8859-1.  Force UTF-8 decoding to handle em-dashes
        # and other multibyte characters correctly.
        html = response.content.decode("utf-8", errors="replace")
        articles = self._parse(html)

        self.log.info("  v %d articles retrieved", len(articles))
        return articles

    def _parse(self, html: str) -> list[Article]:
        seen_urls: set[str] = set()
        articles: list[Article] = []

        for url, raw_content in _ANCHOR_RE.findall(html):
            if url in seen_urls:
                continue

            title = _extract_title(raw_content)
            if not title or title == "(no title)":
                continue

            seen_urls.add(url)
            articles.append(
                Article(
                    title=title,
                    url=url,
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
