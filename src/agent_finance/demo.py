"""Deterministic, entirely synthetic demo workspace."""

from __future__ import annotations

from pathlib import Path

from .db import connect, initialize_database

_ACCOUNTS = (
    ("demo-account-checking", "Everyday checking", "checking", "ARS", "Example Bank"),
    ("demo-account-wallet", "Digital wallet", "wallet", "ARS", "Example Wallet"),
    ("demo-account-usd", "Dollar savings", "savings", "USD", "Example Bank"),
)

_TRANSACTIONS = (
    ("demo-tx-001", "demo-account-checking", "2026-01-02", 2500000, "ARS", "Monthly salary", "Example Employer", "Income", None, 1),
    ("demo-tx-002", "demo-account-checking", "2026-01-05", -500000, "ARS", "Apartment rent", "Example Property", "Housing", "Rent", 0),
    ("demo-tx-003", "demo-account-wallet", "2026-01-07", -85300, "ARS", "Weekly groceries", "Neighborhood Market", "Groceries", None, 0),
    ("demo-tx-004", "demo-account-wallet", "2026-01-10", -24000, "ARS", "Electric service", "Example Utilities", "Utilities", "Electricity", 0),
    ("demo-tx-005", "demo-account-wallet", "2026-01-12", -18000, "ARS", "Restaurant dinner", "Example Bistro", "Dining", None, 0),
    ("demo-tx-006", "demo-account-checking", "2026-01-15", -100000, "ARS", "Savings transfer", "Own savings", "Internal transfer", None, 1),
    ("demo-tx-007", "demo-account-usd", "2026-01-15", 75, "USD", "Savings deposit", "Own checking", "Internal transfer", None, 1),
    ("demo-tx-008", "demo-account-wallet", "2026-01-20", -12500, "ARS", "Streaming service", "Example Streaming", "Subscriptions", None, 0),
)

_EVENTS = (
    ("demo-event-rent", "Apartment rent", "payment", "monthly", "2026-02-05", 5, None, 500000, "ARS", 3, "demo:event:rent"),
    ("demo-event-income", "Monthly salary", "income", "monthly", "2026-02-02", 2, None, 2500000, "ARS", 0, "demo:event:income"),
    ("demo-event-streaming", "Streaming renewal", "renewal", "monthly", "2026-02-20", 20, None, 12500, "ARS", 2, "demo:event:streaming"),
)


def seed_demo(database_path: str | Path) -> dict[str, int]:
    """Insert deterministic synthetic data without duplicating prior seeds."""
    initialize_database(database_path)
    with connect(database_path) as connection:
        connection.executemany(
            """
            INSERT OR IGNORE INTO accounts(id, name, account_type, currency, institution)
            VALUES (?, ?, ?, ?, ?)
            """,
            _ACCOUNTS,
        )
        connection.executemany(
            """
            INSERT OR IGNORE INTO transactions(
                id, account_id, transaction_date, amount, currency, description,
                merchant, category, subcategory, excluded_from_expenses
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            _TRANSACTIONS,
        )
        connection.executemany(
            """
            INSERT OR IGNORE INTO events(
                id, name, event_type, schedule_kind, next_due_date,
                day_of_month, month_of_year, amount, currency, lead_days,
                idempotency_key
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            _EVENTS,
        )
        counts = {
            "accounts": connection.execute(
                "SELECT COUNT(*) FROM accounts WHERE id LIKE 'demo-%'"
            ).fetchone()[0],
            "transactions": connection.execute(
                "SELECT COUNT(*) FROM transactions WHERE id LIKE 'demo-%'"
            ).fetchone()[0],
            "events": connection.execute(
                "SELECT COUNT(*) FROM events WHERE id LIKE 'demo-%'"
            ).fetchone()[0],
        }
    return counts
