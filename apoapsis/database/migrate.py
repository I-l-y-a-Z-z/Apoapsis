"""Simple sequential migration runner."""

import importlib.util
import logging
import sqlite3
from pathlib import Path
from typing import List, Tuple

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).parent.parent.parent / "migrations"


def setup_schema_version_table(conn: sqlite3.Connection) -> None:
    """Ensure the version tracking table exists."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS _schema_version (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )


def get_current_version(conn: sqlite3.Connection) -> int:
    """Get the highest applied migration version."""
    row = conn.execute("SELECT MAX(version) as max_version FROM _schema_version").fetchone()
    return row["max_version"] if row and row["max_version"] is not None else 0


def get_available_migrations() -> List[Tuple[int, str, str]]:
    """Scan the migrations directory and return sorted list of migrations."""
    if not MIGRATIONS_DIR.exists():
        return []

    migrations = []
    for path in MIGRATIONS_DIR.glob("*.py"):
        if path.name.startswith("__"):
            continue

        parts = path.name.split("_", 1)
        if len(parts) == 2 and parts[0].isdigit():
            version = int(parts[0])
            name = path.stem
            migrations.append((version, name, path.name))

    return sorted(migrations, key=lambda x: x[0])


def run_migrations(conn: sqlite3.Connection) -> None:
    """Run all pending migrations in order."""
    setup_schema_version_table(conn)
    current_version = get_current_version(conn)

    available = get_available_migrations()
    pending = [m for m in available if m[0] > current_version]

    if not pending:
        logger.debug("Database is up to date (version %s)", current_version)
        return

    # Turn on foreign keys constraints properly
    conn.execute("PRAGMA foreign_keys=ON")

    for version, module_name, filename in pending:
        logger.info(f"Applying migration {version}: {module_name}")

        # Import the migration module
        spec = importlib.util.spec_from_file_location(
            module_name, MIGRATIONS_DIR / filename
        )
        if not spec or not spec.loader:
            raise ImportError(f"Cannot load migration {filename}")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        # Run upgrade inside a transaction
        try:
            with conn: # Context manager handles commit/rollback
                module.upgrade(conn)
                # Ensure the migration recorded its version
                row = conn.execute("SELECT 1 FROM _schema_version WHERE version = ?", (version,)).fetchone()
                if not row:
                    logger.warning(f"Migration {version} did not insert its version into _schema_version")
        except Exception as e:
            logger.error(f"Failed to apply migration {version}: {e}")
            raise

    logger.info(f"Successfully applied {len(pending)} migrations.")
