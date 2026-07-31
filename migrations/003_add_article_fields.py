"""Add advanced LLM classification fields to articles."""

import sqlite3


def upgrade(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        ALTER TABLE articles ADD COLUMN core_topic TEXT DEFAULT '';
        ALTER TABLE articles ADD COLUMN estimated_impact TEXT DEFAULT '';
        ALTER TABLE articles ADD COLUMN visual_potential TEXT DEFAULT '';
    """)
    conn.execute("INSERT INTO _schema_version (version) VALUES (3)")


def downgrade(conn: sqlite3.Connection) -> None:
    # SQLite ALTER TABLE DROP COLUMN is fully supported in newer versions.
    conn.executescript("""
        ALTER TABLE articles DROP COLUMN core_topic;
        ALTER TABLE articles DROP COLUMN estimated_impact;
        ALTER TABLE articles DROP COLUMN visual_potential;
    """)
    conn.execute("DELETE FROM _schema_version WHERE version = 3")
