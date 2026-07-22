import sqlite3

from agent_finance.db import CURRENT_SCHEMA_VERSION, connect, initialize_database


EXPECTED_TABLES = {
    "schema_migrations",
    "accounts",
    "documents",
    "transactions",
    "events",
    "event_occurrences",
}


def table_names(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    return {row[0] for row in rows}


def test_initialize_database_creates_versioned_schema(tmp_path):
    database_path = tmp_path / "finance.sqlite"

    initialize_database(database_path)

    with connect(database_path) as connection:
        assert EXPECTED_TABLES <= table_names(connection)
        version = connection.execute(
            "SELECT MAX(version) FROM schema_migrations"
        ).fetchone()[0]
        assert version == CURRENT_SCHEMA_VERSION


def test_initialize_database_is_idempotent(tmp_path):
    database_path = tmp_path / "finance.sqlite"

    initialize_database(database_path)
    initialize_database(database_path)

    with connect(database_path) as connection:
        migration_count = connection.execute(
            "SELECT COUNT(*) FROM schema_migrations"
        ).fetchone()[0]
        assert migration_count == CURRENT_SCHEMA_VERSION


def test_connect_enables_foreign_keys(tmp_path):
    database_path = tmp_path / "finance.sqlite"
    initialize_database(database_path)

    with connect(database_path) as connection:
        enabled = connection.execute("PRAGMA foreign_keys").fetchone()[0]

    assert enabled == 1
