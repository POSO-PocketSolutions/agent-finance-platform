"""Deterministic, entirely synthetic demo workspace."""

from __future__ import annotations

from pathlib import Path

from .db import connect, initialize_database

_ACCOUNTS = (
    ("demo-account-checking", "Cuenta corriente diaria", "checking", "ARS", "Banco Demo"),
    ("demo-account-wallet", "Billetera digital", "wallet", "ARS", "Billetera Demo"),
    ("demo-account-usd", "Caja de ahorro en dólares", "savings", "USD", "Banco Demo"),
)

_TRANSACTIONS = (
    ("demo-tx-001", "demo-account-checking", "2026-01-02", 2500000, "ARS", "Sueldo mensual", "Empleador Demo", "Ingresos", None, 1),
    ("demo-tx-002", "demo-account-checking", "2026-01-05", -500000, "ARS", "Alquiler del departamento", "Inmobiliaria Demo", "Vivienda", "Alquiler", 0),
    ("demo-tx-003", "demo-account-wallet", "2026-01-07", -85300, "ARS", "Compra semanal", "Mercado del Barrio", "Supermercado", None, 0),
    ("demo-tx-004", "demo-account-wallet", "2026-01-10", -24000, "ARS", "Servicio de electricidad", "Empresa de Energía Demo", "Servicios", "Electricidad", 0),
    ("demo-tx-005", "demo-account-wallet", "2026-01-12", -18000, "ARS", "Cena en restaurante", "Bistró Demo", "Comidas afuera", None, 0),
    ("demo-tx-006", "demo-account-checking", "2026-01-15", -100000, "ARS", "Transferencia a ahorros", "Cuenta propia", "Transferencia interna", None, 1),
    ("demo-tx-007", "demo-account-usd", "2026-01-15", 75, "USD", "Depósito en ahorros", "Cuenta propia", "Transferencia interna", None, 1),
    ("demo-tx-008", "demo-account-wallet", "2026-01-20", -12500, "ARS", "Servicio de streaming", "Streaming Demo", "Suscripciones", None, 0),
)

_EVENTS = (
    ("demo-event-rent", "Alquiler del departamento", "payment", "monthly", "2026-02-05", 5, None, 500000, "ARS", 3, "demo:event:rent"),
    ("demo-event-income", "Sueldo mensual", "income", "monthly", "2026-02-02", 2, None, 2500000, "ARS", 0, "demo:event:income"),
    ("demo-event-streaming", "Renovación de streaming", "renewal", "monthly", "2026-02-20", 20, None, 12500, "ARS", 2, "demo:event:streaming"),
)


def seed_demo(database_path: str | Path) -> dict[str, int]:
    """Insert deterministic synthetic data without duplicating prior seeds."""
    initialize_database(database_path)
    with connect(database_path) as connection:
        connection.executemany(
            """
            INSERT INTO accounts(id, name, account_type, currency, institution)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name,
                account_type=excluded.account_type,
                currency=excluded.currency,
                institution=excluded.institution
            """,
            _ACCOUNTS,
        )
        connection.executemany(
            """
            INSERT INTO transactions(
                id, account_id, transaction_date, amount, currency, description,
                merchant, category, subcategory, excluded_from_expenses
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                account_id=excluded.account_id,
                transaction_date=excluded.transaction_date,
                amount=excluded.amount,
                currency=excluded.currency,
                description=excluded.description,
                merchant=excluded.merchant,
                category=excluded.category,
                subcategory=excluded.subcategory,
                excluded_from_expenses=excluded.excluded_from_expenses
            """,
            _TRANSACTIONS,
        )
        connection.executemany(
            """
            INSERT INTO events(
                id, name, event_type, schedule_kind, next_due_date,
                day_of_month, month_of_year, amount, currency, lead_days,
                idempotency_key
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name,
                event_type=excluded.event_type,
                schedule_kind=excluded.schedule_kind,
                next_due_date=excluded.next_due_date,
                day_of_month=excluded.day_of_month,
                month_of_year=excluded.month_of_year,
                amount=excluded.amount,
                currency=excluded.currency,
                lead_days=excluded.lead_days,
                idempotency_key=excluded.idempotency_key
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
