"""Database schema definition and seed data."""

# We keep the schema in the initial migration, but this file
# defines Seed data and lookup constants.

LLM_CATEGORIES_SEED = [
    ("ignore", "#9ca3af", 1),
    ("maybe", "#f59e0b", 2),
    ("post", "#22c55e", 3),
    ("breaking", "#ef4444", 4),
]

USER_CATEGORIES_SEED = [
    ("To Investigate", "#8b5cf6", "🔍"),
    ("Must Read", "#3b82f6", "⭐"),
]

def seed_categories(conn) -> None:
    """Insert seed categories if they don't exist."""
    conn.executemany(
        """
        INSERT OR IGNORE INTO llm_categories (name, color, sort_order)
        VALUES (?, ?, ?)
        """,
        LLM_CATEGORIES_SEED
    )

    conn.executemany(
        """
        INSERT OR IGNORE INTO user_categories (name, color, icon)
        VALUES (?, ?, ?)
        """,
        USER_CATEGORIES_SEED
    )
