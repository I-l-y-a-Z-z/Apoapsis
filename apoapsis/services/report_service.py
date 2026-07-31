"""Report generation service using Gemini API."""

import os
import datetime
import requests
import logging

from apoapsis.database.connection import Database
from apoapsis.database.repositories.article import ArticleRepository
from apoapsis.database.repositories.daily_report import DailyReportRepository
from apoapsis.config import settings

logger = logging.getLogger(__name__)


class ReportService:
    def __init__(self, db: Database):
        self.db = db

    def build_daily_report(self, date_str: str | None = None) -> dict:
        """
        Builds the daily report for a given date.
        If date_str is omitted, defaults to today's date (YYYY-MM-DD).
        """
        if not date_str:
            date_str = datetime.date.today().isoformat()

        with self.db.transaction() as conn:
            article_repo = ArticleRepository(conn)
            report_repo = DailyReportRepository(conn)

            # 1. Fetch from last 24h
            recent_articles = article_repo.get_last_24h()

            # 2. Group into buckets
            buckets = {
                "breaking": [],
                "post": [],
                "maybe": [],
                "ignore": []
            }

            for article in recent_articles:
                cat = article.get("llm_category")
                if cat in buckets:
                    buckets[cat].append(article)
                else:
                    buckets["ignore"].append(article)

            # 3. Sort 'post' bucket: group by core_topic, then 'good' visual_potential first
            buckets["post"].sort(
                key=lambda a: (a.get("core_topic") or "ZZZ", 0 if a.get("visual_potential") == "good" else 1)
            )

            # 4. Count for logging
            logger.info(
                f"Building report for {date_str} — "
                f"Breaking: {len(buckets['breaking'])}, "
                f"Post: {len(buckets['post'])}, "
                f"Maybe: {len(buckets['maybe'])}, "
                f"Ignore: {len(buckets['ignore'])}"
            )

            # 5. Persist the raw buckets (llm_content_plan stays NULL initially)
            report_repo.upsert(date_str, buckets)

        # 6. Generate the LLM plan (this takes time)
        llm_plan = self._generate_llm_plan(buckets["breaking"], buckets["post"])

        # 7. Update the DB with the generated plan
        with self.db.transaction() as conn:
            report_repo = DailyReportRepository(conn)
            report_repo.update_llm_plan(date_str, llm_plan)
            # Re-fetch the fully constructed report to return it
            final_report = report_repo.get_by_date(date_str)

        return final_report or {}

    def _generate_llm_plan(self, breaking: list, post: list) -> str:
        """
        Calls Gemini API directly to generate a markdown content plan.
        Only feeds 'breaking' and 'post' articles to save context and focus the plan.
        """
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return "⚠️ **Warning**: `GEMINI_API_KEY` is not set in the environment. Content plan generation skipped."

        if not breaking and not post:
            return "No breaking or post-worthy articles found in the last 24 hours. Nothing to plan."

        # Format articles into a prompt strings
        prompt = "Create a brief, daily editorial content plan based on these articles from the last 24 hours. "
        prompt += "Organize by Breaking News (highest priority) and General Posts. Suggest interesting angles for each.\n\n"

        if breaking:
            prompt += "🚨 BREAKING ARTICLES:\n"
            for a in breaking:
                topic = a.get("core_topic") or "General"
                prompt += f"- [{topic}] {a.get('title')} ({a.get('url')})\n"

        if post:
            prompt += "\n📝 POST CANDIDATES:\n"
            for a in post:
                topic = a.get("core_topic") or "General"
                viz = a.get("visual_potential") or "unknown"
                prompt += f"- [{topic}] {a.get('title')} (Visuals: {viz}) ({a.get('url')})\n"

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "systemInstruction": {
                "parts": [{"text": "You are the managing editor of a tech news site. Produce a clear, actionable markdown content plan."}]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}]
                }
            ],
            "generationConfig": {
                "temperature": 0.5,
                "maxOutputTokens": 2048,
            }
        }

        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=30)
            resp.raise_for_status()

            data = resp.json()
            candidates = data.get("candidates", [])
            if candidates and candidates[0].get("content", {}).get("parts"):
                return candidates[0]["content"]["parts"][0]["text"]
            else:
                return f"Error: Unexpected Gemini API response format: {data}"

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to generate LLM plan from Gemini: {e}")
            if e.response is not None:
                logger.error(f"Response body: {e.response.text}")
            return f"❌ Failed to reach Gemini API: {str(e)}"
