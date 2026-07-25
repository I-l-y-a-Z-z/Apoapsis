"""Repository for LLM and user categories."""

from typing import List, Optional
import sqlite3

from .base import BaseRepository


class LlmCategoryRepository(BaseRepository):

    def get_all(self) -> List[sqlite3.Row]:
        return self._fetchall("SELECT * FROM llm_categories ORDER BY sort_order ASC")

    def get_by_name(self, name: str) -> Optional[sqlite3.Row]:
        return self._fetchone("SELECT * FROM llm_categories WHERE name = ?", (name,))


class UserCategoryRepository(BaseRepository):

    def get_all(self) -> List[sqlite3.Row]:
        return self._fetchall("SELECT * FROM user_categories ORDER BY created_at ASC")

    def get_by_id(self, category_id: int) -> Optional[sqlite3.Row]:
        return self._fetchone("SELECT * FROM user_categories WHERE id = ?", (category_id,))

    def create(self, name: str, color: str = "#3b82f6", icon: str = "") -> int:
        cursor = self._execute(
            "INSERT INTO user_categories (name, color, icon) VALUES (?, ?, ?)",
            (name, color, icon)
        )
        return cursor.lastrowid

    def update(self, category_id: int, name: str, color: str, icon: str) -> None:
        self._execute(
            """
            UPDATE user_categories
            SET name = ?, color = ?, icon = ?
            WHERE id = ?
            """,
            (name, color, icon, category_id)
        )

    def delete(self, category_id: int) -> None:
        # Before deleting, nullify references in articles
        self._execute("UPDATE articles SET user_category_id = NULL WHERE user_category_id = ?", (category_id,))
        self._execute("DELETE FROM user_categories WHERE id = ?", (category_id,))
