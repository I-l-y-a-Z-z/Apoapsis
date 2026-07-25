"""Initial database schema."""

import sqlite3
from apoapsis.database.schema import seed_categories


def upgrade(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        -- LLM-assigned categories (system-defined, not user-editable)
        CREATE TABLE IF NOT EXISTS llm_categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE CHECK(name IN ('ignore', 'maybe', 'post', 'breaking')),
            color TEXT NOT NULL DEFAULT '#6b7280',
            description TEXT DEFAULT '',
            sort_order INTEGER NOT NULL DEFAULT 0
        );

        -- User-defined categories (e.g. "to investigate", "must read", "favorite")
        CREATE TABLE IF NOT EXISTS user_categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            color TEXT NOT NULL DEFAULT '#3b82f6',
            icon TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        -- News sources (seeded from config.py, manageable via dashboard)
        CREATE TABLE IF NOT EXISTS sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            source_type TEXT NOT NULL CHECK(source_type IN ('voting', 'editorial')),
            extractor_cls TEXT NOT NULL,
            extractor_kwargs TEXT DEFAULT '{}',
            domain TEXT DEFAULT '',
            fetch_limit INTEGER NOT NULL DEFAULT 10,
            fetch_timeout INTEGER NOT NULL DEFAULT 10,
            enabled INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        -- Articles (core table)
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            url TEXT NOT NULL UNIQUE,
            normalised_url TEXT NOT NULL,
            source_id INTEGER NOT NULL REFERENCES sources(id),
            score INTEGER NOT NULL DEFAULT 0,
            source_type TEXT NOT NULL CHECK(source_type IN ('voting', 'editorial')),
            llm_category TEXT REFERENCES llm_categories(name),
            user_category_id INTEGER REFERENCES user_categories(id),
            read INTEGER NOT NULL DEFAULT 0,
            bookmarked INTEGER NOT NULL DEFAULT 0,
            content TEXT DEFAULT NULL,
            content_fetched_at TEXT DEFAULT NULL,
            content_fetch_error TEXT DEFAULT NULL,
            notes TEXT DEFAULT '',
            first_seen_at TEXT NOT NULL DEFAULT (datetime('now')),
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        -- Pipeline fetch history
        CREATE TABLE IF NOT EXISTS pipeline_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at TEXT NOT NULL,
            completed_at TEXT DEFAULT NULL,
            articles_fetched INTEGER NOT NULL DEFAULT 0,
            articles_new INTEGER NOT NULL DEFAULT 0,
            articles_classified INTEGER NOT NULL DEFAULT 0,
            duration_ms INTEGER DEFAULT NULL,
            status TEXT NOT NULL DEFAULT 'running'
                CHECK(status IN ('running', 'completed', 'failed'))
        );

        -- Per-source error tracking
        CREATE TABLE IF NOT EXISTS pipeline_errors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pipeline_run_id INTEGER NOT NULL REFERENCES pipeline_runs(id),
            source_name TEXT NOT NULL,
            error_type TEXT NOT NULL,
            error_message TEXT NOT NULL,
            occurred_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        -- Indexes for query performance
        CREATE INDEX idx_articles_normalised_url ON articles(normalised_url);
        CREATE INDEX idx_articles_source_id ON articles(source_id);
        CREATE INDEX idx_articles_llm_category ON articles(llm_category);
        CREATE INDEX idx_articles_user_category ON articles(user_category_id);
        CREATE INDEX idx_articles_read ON articles(read);
        CREATE INDEX idx_articles_bookmarked ON articles(bookmarked);
        CREATE INDEX idx_articles_first_seen_at ON articles(first_seen_at DESC);
        CREATE INDEX idx_articles_score ON articles(score DESC);
    """)

    # Insert seed data
    seed_categories(conn)

    # Finalize schema version
    conn.execute("INSERT INTO _schema_version (version) VALUES (1)")


def downgrade(conn: sqlite3.Connection) -> None:
    # Dropping in reverse dependency order
    conn.executescript("""
        DROP TABLE IF EXISTS pipeline_errors;
        DROP TABLE IF EXISTS pipeline_runs;
        DROP TABLE IF EXISTS articles;
        DROP TABLE IF EXISTS sources;
        DROP TABLE IF EXISTS user_categories;
        DROP TABLE IF EXISTS llm_categories;
    """)
    conn.execute("DELETE FROM _schema_version WHERE version = 1")
