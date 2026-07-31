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
            "You are a strict tech news classifier for a highly technical engineering audience. "
            "Classify the article title and extract metadata. "
            "Return ONLY valid JSON — no markdown fences, no explanation.\n\n"
            "Required JSON fields:\n"
            "  \"classification\": \"ignore\" | \"maybe\" | \"post\" | \"breaking\"\n"
            "  \"core_topic\": string — MANDATORY 1-3 word label. NEVER empty. "
            "If the article is vague or ambiguous, use the nearest broad category from: "
            "\"Tech Industry\", \"Career\", \"Programming\", \"AI\", \"Hardware\", \"Security\", "
            "\"Science\", \"Web Dev\", \"Open Source\", \"Business\", \"Networking\".\n"
            "  \"estimated_impact\": \"high\" | \"medium\" | \"low\"\n"
            "  \"visual_potential\": \"good\" | \"average\" | \"poor\"\n\n"
            "Classification rules:\n"
            "  ignore   — DEFAULT (90%). Not useful for a technical developer audience. "
            "Includes personal essays, generic career advice, listicles, non-tech content.\n"
            "  maybe    — Technical and interesting, but not urgent.\n"
            "  post     — Must-read: novel research, major release, or significant industry event.\n"
            "  breaking — Rare: industry-earthquake level news only."
        )

    def classify_title(self, title: str) -> dict:
        """Ask Ollama to classify a single title."""
        if not self.available:
            return {}

        prompt = f"Title: \"{title}\""

        payload = {
            "model": self.model,
            "system": self.get_system_prompt(),
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0.0,
            }
        }

        try:
            resp = requests.post(self.endpoint, json=payload, timeout=self.timeout)
            resp.raise_for_status()

            data = resp.json()
            response_text = data.get("response", "").strip()
            
            try:
                parsed = json.loads(response_text)
                return parsed
            except json.JSONDecodeError:
                self.log.warning("Ollama returned invalid JSON '%s' for '%s'", response_text, title)
                return {}

        except requests.RequestException as e:
            self.log.error("Failed to run classification API: %s", e)
            self.available = False
            return {}


    def process_batch(self, articles: list[Article]) -> list[Article]:
        """
        Classifies a list of articles, returning copies with the classification populated.
        Fails fast if Ollama is down.
        """
        if not self.available:
            return articles

        categorized = []

        self.log.info("Classifying %d new articles using %s...", len(articles), self.model)

        for idx, article in enumerate(articles, 1):
            category_data = self.classify_title(article.title)

            if category_data:
                cat = category_data.get("classification")
                if cat not in ('ignore', 'maybe', 'post', 'breaking'):
                    cat = 'ignore'  # Failsafe for unexpected values

                # core_topic must never be stored as an empty string — fall back to a
                # generic label so the UI always has something meaningful to display.
                core_topic = category_data.get("core_topic") or "Tech"

                classified_article = replace(
                    article,
                    category=cat,
                    core_topic=core_topic,
                    estimated_impact=category_data.get("estimated_impact", ""),
                    visual_potential=category_data.get("visual_potential", "")
                )
            else:
                cat = None
                classified_article = replace(article, category=None)

            categorized.append(classified_article)

            self.log.debug(
                "[%d/%d] Classified -> %s (Title: %s)",
                idx, len(articles),
                cat or "None",
                article.title[:40] + "..." if len(article.title) > 40 else article.title
            )

        return categorized
