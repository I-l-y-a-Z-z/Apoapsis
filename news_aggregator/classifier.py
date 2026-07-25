"""
Ollama-powered LLM classifier for news articles.
"""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from enum import Enum
from typing import Optional

import requests

from .extractors import Article


class NewsCategory(Enum):
    IGNORE = "ignore"      # Not interesting to be posted
    MAYBE = "maybe"        # Interesting but might not be relevant to post
    POST = "post"          # Interesting and relevant to post
    BREAKING = "breaking"  # Breaking news


class ArticleClassifier:
    """
    Categorizes article titles using a local Ollama LLM endpoint.
    Defaults to Llama 3.2.
    """

    def __init__(
        self,
        endpoint: str = "http://localhost:11434/api/generate",
        model: str = "llama3.2",
        timeout: int = 60,
    ) -> None:
        self.endpoint = endpoint
        self.model = model
        self.timeout = timeout
        self.log = logging.getLogger(self.__class__.__name__)

        # Test connection silently
        self.available = self._check_availability()
        if not self.available:
            self.log.warning(
                "Ollama is not available at %s. Classification will be disabled.",
                self.endpoint.rsplit("/api", 1)[0]
            )

    def _check_availability(self) -> bool:
        """Ping Ollama to check if it's up."""
        try:
            base_url = self.endpoint.rsplit("/api", 1)[0]
            resp = requests.get(base_url, timeout=2)
            return resp.status_code == 200
        except (requests.RequestException, ValueError):
            return False

    def get_system_prompt(self) -> str:
        return (
            "You are a strict technical news editor for a popular Moroccan tech Instagram page. "
            "Your audience consists of Moroccan developers, IT students, and tech enthusiasts who speak Darija and French.\n\n"
            "Given a news article title, you must classify it into exactly ONE of these four categories:\n"
            "- 'ignore': Clickbait, spam, highly niche topics (e.g., minor library patches), or irrelevant foreign startup news.\n"
            "- 'maybe': Moderately interesting gadgets, tech rumors, or general news that might not drive strong engagement with Moroccan youth or devs.\n"
            "- 'post': High-quality, engaging tech news, practical AI tools, web dev updates, or Moroccan tech ecosystem news (local startups, bootcamps, tech events).\n"
            "- 'breaking': Major industry shifts, massive AI model releases (e.g., GPT-5, Llama 3), severe cybersecurity vulnerabilities, Moroccan internet outages, or huge local tech/government digitisation announcements.\n\n"
            "CRITICAL INSTRUCTION:\n"
            "Return ONLY the category name in lowercase (ignore, maybe, post, breaking).\n"
            "Do not output any punctuation, no reasoning, no preamble, and no extra words."
        )

    def classify_title(self, title: str) -> Optional[NewsCategory]:
        """Ask Ollama to classify a single title."""
        if not self.available:
            return None

        prompt = f"Title: \"{title}\""

        payload = {
            "model": self.model,
            "system": self.get_system_prompt(),
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.0,  # Zero for deterministic output
            }
        }

        try:
            resp = requests.post(self.endpoint, json=payload, timeout=self.timeout)
            resp.raise_for_status()

            data = resp.json()
            response_text = data.get("response", "").strip().lower()

            # Clean up the response in case the LLM ignored formatting rules
            for cat in NewsCategory:
                if cat.value in response_text:
                    return cat

            self.log.warning("Ollama returned unparseable category '%s' for '%s'", response_text, title)
            return None

        except requests.RequestException as e:
            self.log.error("Failed to run classification API: %s", e)
            self.available = False  # Disable for remainder of run
            return None

    def process_batch(self, articles: list[Article]) -> list[Article]:
        """
        Classifies a list of articles, returning copies with the `category` populated.
        Fails fast if Ollama is down.
        """
        if not self.available:
            return articles

        categorized = []

        self.log.info("Classifying %d new articles using %s...", len(articles), self.model)

        for idx, article in enumerate(articles, 1):
            category = self.classify_title(article.title)

            # Replace frozen dataclass appropriately
            classified_article = replace(article, category=category.value if category else None)
            categorized.append(classified_article)

            self.log.debug(
                "[%d/%d] Classified -> %s (Title: %s)",
                idx, len(articles),
                category.value if category else "None",
                article.title[:40] + "..." if len(article.title) > 40 else article.title
            )

        return categorized
