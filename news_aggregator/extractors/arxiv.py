"""
ArXiv RSS feed extractor — strips LaTeX math from titles.
"""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET

from ..extractors import Article, SourceExtractor


# Regex to strip LaTeX math and commands from titles.
#
# Order matters: remove display math and inline math first,
# then command invocations, then leftover standalone backslashes.
_LATEX_CLEANUP = re.compile(
    r"\$\$(.*?)\$\$"       # display math  $$...$$
    r"|" r"\$(.*?)\$"       # inline math   $...$
    r"|" r"\\[a-zA-Z]+\{(.*?)\}"  # command with braces  \textsc{...}
    r"|" r"\\[a-zA-Z]+"     # standalone command  \mathbb (no braces)
    r"|" r"\\ "             # escaped space
    r"|" r"[{}]"            # stray braces
)


def strip_latex(text: str) -> str:
    """
    Remove LaTeX math and command markup from a string.

    ``$E = mc^2$`` → ``E = mc^2``
    ``\\textsc{Foo}`` → ``Foo``

    Whitespace is normalised after stripping.
    """
    result = _LATEX_CLEANUP.sub(
        lambda m: (m.group(1) or m.group(2) or m.group(3) or "").strip(),
        text,
    )
    # Collapse multiple spaces / nbsp
    return re.sub(r"\s+", " ", result).strip()


# ArXiv RSS namespaces (Atom wrapper around RSS 2.0 items)
_ARXIV_NS = "http://www.w3.org/2005/Atom"
_ARXIV_ENTRY = f"{{{_ARXIV_NS}}}entry"
_ARXIV_TITLE = f"{{{_ARXIV_NS}}}title"
_ARXIV_LINK = f"{{{_ARXIV_NS}}}link"


class ArxivExtractor(SourceExtractor):
    """
    Fetches the latest papers from one or more ArXiv categories via RSS.

    Strips LaTeX math from titles so output is plain-text readable.

    Example::

        ArxivExtractor(categories=["cs.AI", "cs.LG"], limit=5)

    Each category is a separate feed request (ArXiv has one RSS feed per
    category).  Results are merged and sorted by the order they arrive.
    """

    source_name = "ArXiv"

    _BASE = "https://arxiv.org/rss/{category}"

    def __init__(
        self,
        categories: list[str],
        limit: int = 5,
        timeout: int = 15,
    ) -> None:
        super().__init__(limit=limit, timeout=timeout)
        self.categories = categories
        self.log = logging.getLogger(f"{self.__class__.__name__}")

    def fetch(self) -> list[Article]:
        articles: list[Article] = []
        for cat in self.categories:
            articles.extend(self._fetch_category(cat))
        return articles[: self.limit * len(self.categories)]

    def _fetch_category(self, category: str) -> list[Article]:
        self.log.info(
            "Fetching latest papers from ArXiv %s …", category
        )

        url = self._BASE.format(category=category)
        response = self._get(url)
        root = ET.fromstring(response.content)
        channel = root.find("channel")
        if channel is None:
            self.log.warning("ArXiv %s: missing <channel> — skipping.", category)
            return []

        items = channel.findall("item")
        articles: list[Article] = []

        for item in items[: self.limit]:
            raw_title = item.findtext("title", "(no title)")
            url = item.findtext("link", "").strip()

            articles.append(
                Article(
                    title=strip_latex(raw_title),
                    url=url,
                    source=f"ArXiv {category}",
                    score=0,
                    source_type="editorial",
                )
            )

        self.log.info("  v %d papers from ArXiv %s", len(articles), category)
        return articles