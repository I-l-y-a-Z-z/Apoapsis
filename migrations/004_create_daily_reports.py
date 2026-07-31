"""Add daily_reports table for 24-hour article snapshots and LLM content plans."""

import sqlite3


def upgrade(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS daily_reports (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            report_date       TEXT NOT NULL UNIQUE,
            breaking_articles TEXT NOT NULL DEFAULT '[]',
            post_articles     TEXT NOT NULL DEFAULT '[]',
            maybe_articles    TEXT NOT NULL DEFAULT '[]',
            ignore_articles   TEXT NOT NULL DEFAULT '[]',
            llm_content_plan  TEXT DEFAULT NULL,
            created_at        TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at        TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE INDEX IF NOT EXISTS idx_daily_reports_date ON daily_reports(report_date);
    """)

    conn.execute("INSERT INTO _schema_version (version) VALUES (4)")


def downgrade(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        DROP INDEX IF EXISTS idx_daily_reports_date;
        DROP TABLE IF EXISTS daily_reports;
    """)
    conn.execute("DELETE FROM _schema_version WHERE version = 4")
