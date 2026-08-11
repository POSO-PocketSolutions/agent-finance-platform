"""Business services shared by CLI, HTTP, schedulers, and MCP."""

from __future__ import annotations

import re
import uuid
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .db import connect

_MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_EVENT_TYPES = {
    "payment",
    "income",
    "card_closing",
    "renewal",
    "savings",
    "reconciliation",
    "reminder",
}
_SCHEDULE_KINDS = {"one_time", "monthly", "yearly"}


def _number(value: float | int | None) -> float | int:
    number = float(value or 0)
    return int(number) if number.is_integer() else round(number, 2)


def _account_result(row: Any, *, created: bool) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "account_type": row["account_type"],
        "currency": row["currency"],
        "institution": row["institution"],
        "status": row["status"],
        "idempotency_key": row["idempotency_key"],
        "created": created,
    }


def add_account(
    database_path: str | Path,
    *,
    name: str,
    account_type: str,
    currency: str,
    institution: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Create an account that transactions and imports can reference."""
    if not name.strip():
        raise ValueError("name is required")
    if not account_type.strip():
        raise ValueError("account_type is required")
    normalized_currency = currency.strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", normalized_currency):
        raise ValueError("currency must be a three-letter code")
    with connect(database_path) as connection:
        if idempotency_key:
            existing = connection.execute(
                "SELECT * FROM accounts WHERE idempotency_key=?", (idempotency_key,)
            ).fetchone()
            if existing:
                return _account_result(existing, created=False)
        account_id = f"account-{uuid.uuid4()}"
        connection.execute(
            """
            INSERT INTO accounts(
                id, name, account_type, currency, institution, idempotency_key
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                account_id,
                name.strip(),
                account_type.strip(),
                normalized_currency,
                institution,
                idempotency_key,
            ),
        )
        row = connection.execute(
            "SELECT * FROM accounts WHERE id=?", (account_id,)
        ).fetchone()
    return _account_result(row, created=True)


def _transaction_result(row: Any, *, created: bool) -> dict[str, Any]:
    return {
        "id": row["id"],
        "account_id": row["account_id"],
        "transaction_date": row["transaction_date"],
        "amount": _number(row["amount"]),
        "currency": row["currency"],
        "description": row["description"],
        "merchant": row["merchant"],
        "category": row["category"],
        "subcategory": row["subcategory"],
        "excluded_from_expenses": bool(row["excluded_from_expenses"]),
        "document_id": row["document_id"],
        "idempotency_key": row["idempotency_key"],
        "created": created,
    }


def add_transaction(
    database_path: str | Path,
    *,
    account_id: str,
    transaction_date: str,
    amount: float,
    currency: str,
    description: str,
    merchant: str | None = None,
    category: str | None = None,
    subcategory: str | None = None,
    excluded_from_expenses: bool = False,
    document_id: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Validate and insert one transaction, safely handling agent retries."""
    try:
        date.fromisoformat(transaction_date)
    except ValueError as exc:
        raise ValueError("transaction_date must use YYYY-MM-DD format") from exc
    normalized_currency = currency.strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", normalized_currency):
        raise ValueError("currency must be a three-letter code")
    if not description.strip():
        raise ValueError("description is required")
    if float(amount) == 0:
        raise ValueError("amount cannot be zero")

    with connect(database_path) as connection:
        if idempotency_key:
            existing = connection.execute(
                "SELECT * FROM transactions WHERE idempotency_key=?",
                (idempotency_key,),
            ).fetchone()
            if existing:
                return _transaction_result(existing, created=False)
        account = connection.execute(
            "SELECT currency FROM accounts WHERE id=? AND status='active'", (account_id,)
        ).fetchone()
        if not account:
            raise ValueError("account does not exist or is inactive")
        if account["currency"] != normalized_currency:
            raise ValueError("transaction currency must match account currency")

        transaction_id = f"tx-{uuid.uuid4()}"
        connection.execute(
            """
            INSERT INTO transactions(
                id, account_id, transaction_date, amount, currency, description,
                merchant, category, subcategory, excluded_from_expenses,
                document_id, idempotency_key
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                transaction_id,
                account_id,
                transaction_date,
                amount,
                normalized_currency,
                description.strip(),
                merchant,
                category,
                subcategory,
                int(excluded_from_expenses),
                document_id,
                idempotency_key,
            ),
        )
        row = connection.execute(
            "SELECT * FROM transactions WHERE id=?", (transaction_id,)
        ).fetchone()
    return _transaction_result(row, created=True)


def _event_result(row: Any, *, created: bool) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "event_type": row["event_type"],
        "schedule_kind": row["schedule_kind"],
        "next_due_date": row["next_due_date"],
        "day_of_month": row["day_of_month"],
        "month_of_year": row["month_of_year"],
        "amount": _number(row["amount"]) if row["amount"] is not None else None,
        "currency": row["currency"],
        "lead_days": row["lead_days"],
        "status": row["status"],
        "notes": row["notes"],
        "idempotency_key": row["idempotency_key"],
        "created": created,
    }


def add_event(
    database_path: str | Path,
    *,
    name: str,
    event_type: str,
    schedule_kind: str,
    next_due_date: str,
    amount: float | None = None,
    currency: str | None = None,
    lead_days: int = 0,
    notes: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Validate and create a one-time or recurring financial event."""
    if not name.strip():
        raise ValueError("name is required")
    if event_type not in _EVENT_TYPES:
        raise ValueError(f"event_type must be one of: {', '.join(sorted(_EVENT_TYPES))}")
    if schedule_kind not in _SCHEDULE_KINDS:
        raise ValueError(
            f"schedule_kind must be one of: {', '.join(sorted(_SCHEDULE_KINDS))}"
        )
    try:
        due = date.fromisoformat(next_due_date)
    except ValueError as exc:
        raise ValueError("next_due_date must use YYYY-MM-DD format") from exc
    if lead_days < 0:
        raise ValueError("lead_days cannot be negative")
    normalized_currency = currency.strip().upper() if currency else None
    if normalized_currency and not re.fullmatch(r"[A-Z]{3}", normalized_currency):
        raise ValueError("currency must be a three-letter code")
    if amount is not None and normalized_currency is None:
        raise ValueError("currency is required when amount is provided")

    day_of_month = due.day if schedule_kind in {"monthly", "yearly"} else None
    month_of_year = due.month if schedule_kind == "yearly" else None
    with connect(database_path) as connection:
        if idempotency_key:
            existing = connection.execute(
                "SELECT * FROM events WHERE idempotency_key=?", (idempotency_key,)
            ).fetchone()
            if existing:
                return _event_result(existing, created=False)
        event_id = f"event-{uuid.uuid4()}"
        connection.execute(
            """
            INSERT INTO events(
                id, name, event_type, schedule_kind, next_due_date,
                day_of_month, month_of_year, amount, currency, lead_days,
                notes, idempotency_key
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                name.strip(),
                event_type,
                schedule_kind,
                due.isoformat(),
                day_of_month,
                month_of_year,
                amount,
                normalized_currency,
                lead_days,
                notes,
                idempotency_key,
            ),
        )
        row = connection.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
    return _event_result(row, created=True)


def get_upcoming_events(
    database_path: str | Path, *, from_date: str, days: int
) -> list[dict[str, Any]]:
    """List active events due in an inclusive date window."""
    try:
        start = date.fromisoformat(from_date)
    except ValueError as exc:
        raise ValueError("from_date must use YYYY-MM-DD format") from exc
    if days < 0:
        raise ValueError("days cannot be negative")
    end = start + timedelta(days=days)
    with connect(database_path) as connection:
        rows = connection.execute(
            """
            SELECT id, name, event_type, schedule_kind, next_due_date, amount,
                   currency, lead_days, notes
            FROM events
            WHERE status='active' AND next_due_date BETWEEN ? AND ?
            ORDER BY next_due_date, name
            """,
            (start.isoformat(), end.isoformat()),
        ).fetchall()
    return [
        {
            "id": row["id"],
            "name": row["name"],
            "event_type": row["event_type"],
            "schedule_kind": row["schedule_kind"],
            "due_date": row["next_due_date"],
            "reminder_date": (
                date.fromisoformat(row["next_due_date"])
                - timedelta(days=row["lead_days"])
            ).isoformat(),
            "amount": _number(row["amount"]) if row["amount"] is not None else None,
            "currency": row["currency"],
            "lead_days": row["lead_days"],
            "notes": row["notes"],
        }
        for row in rows
    ]


def get_month_summary(database_path: str | Path, month: str) -> dict[str, Any]:
    """Return budget income, expenses, and net grouped by currency."""
    if not _MONTH_PATTERN.fullmatch(month):
        raise ValueError("month must use YYYY-MM format")

    with connect(database_path) as connection:
        currencies = {
            row[0]
            for row in connection.execute(
                "SELECT currency FROM accounts UNION SELECT currency FROM transactions"
            )
        }
        rows = connection.execute(
            """
            SELECT currency,
                   SUM(CASE
                       WHEN amount > 0 AND COALESCE(category, '') NOT IN ('Internal transfer', 'Transferencia interna')
                       THEN amount ELSE 0 END) AS income,
                   SUM(CASE
                       WHEN amount < 0 AND excluded_from_expenses = 0
                       THEN -amount ELSE 0 END) AS expenses,
                   SUM(CASE
                       WHEN (amount > 0 AND COALESCE(category, '') NOT IN ('Internal transfer', 'Transferencia interna'))
                         OR (amount < 0 AND excluded_from_expenses = 0)
                       THEN 1 ELSE 0 END) AS transaction_count
            FROM transactions
            WHERE substr(transaction_date, 1, 7) = ?
            GROUP BY currency
            """,
            (month,),
        ).fetchall()

    by_currency = {row["currency"]: row for row in rows}
    result: dict[str, dict[str, float | int]] = {}
    for currency in sorted(currencies):
        row = by_currency.get(currency)
        income = _number(row["income"] if row else 0)
        expenses = _number(row["expenses"] if row else 0)
        result[currency] = {
            "income": income,
            "expenses": expenses,
            "net": _number(float(income) - float(expenses)),
            "transaction_count": int(row["transaction_count"] if row else 0),
        }
    return {"month": month, "currencies": result}


def get_dashboard_data(
    database_path: str | Path, *, month: str | None = None, hide_income: bool = False
) -> dict[str, Any]:
    """Build the safe dashboard payload, optionally omitting all income values."""
    with connect(database_path) as connection:
        months = [
            row[0]
            for row in connection.execute(
                """
                SELECT DISTINCT substr(transaction_date, 1, 7) AS month
                FROM transactions
                WHERE transaction_date IS NOT NULL
                ORDER BY month DESC
                """
            )
        ]
    active_month = month or (months[0] if months else date.today().strftime("%Y-%m"))
    if not _MONTH_PATTERN.fullmatch(active_month):
        raise ValueError("month must use YYYY-MM format")

    summary = get_month_summary(database_path, active_month)["currencies"]
    if hide_income:
        summary = {
            currency: {**values, "income": None, "net": None}
            for currency, values in summary.items()
        }

    start = date.fromisoformat(f"{active_month}-01")
    if start.month == 12:
        end = date(start.year + 1, 1, 1)
    else:
        end = date(start.year, start.month + 1, 1)

    with connect(database_path) as connection:
        transaction_rows = connection.execute(
            """
            SELECT id, transaction_date, amount, currency, description, merchant,
                   category, subcategory
            FROM transactions
            WHERE transaction_date >= ? AND transaction_date < ?
              AND (
                    (? = 1 AND amount < 0 AND excluded_from_expenses = 0)
                 OR (? = 0 AND (
                        (amount > 0 AND COALESCE(category, '') NOT IN ('Internal transfer', 'Transferencia interna'))
                     OR (amount < 0 AND excluded_from_expenses = 0)
                 ))
              )
            ORDER BY transaction_date DESC, id DESC
            LIMIT 100
            """,
            (start.isoformat(), end.isoformat(), int(hide_income), int(hide_income)),
        ).fetchall()
        category_rows = connection.execute(
            """
            SELECT COALESCE(category, 'Uncategorized') AS category,
                   currency, SUM(-amount) AS amount, COUNT(*) AS count
            FROM transactions
            WHERE transaction_date >= ? AND transaction_date < ?
              AND amount < 0 AND excluded_from_expenses = 0
            GROUP BY category, currency
            ORDER BY currency, amount DESC
            """,
            (start.isoformat(), end.isoformat()),
        ).fetchall()
        upcoming_rows = connection.execute(
            """
            SELECT id, name, event_type, next_due_date, amount, currency, lead_days
            FROM events
            WHERE status='active' AND next_due_date >= ?
              AND (? = 0 OR event_type <> 'income')
            ORDER BY next_due_date, name
            LIMIT 12
            """,
            (start.isoformat(), int(hide_income)),
        ).fetchall()

    if hide_income:
        expense_counts: dict[str, int] = {}
        for row in category_rows:
            expense_counts[row["currency"]] = (
                expense_counts.get(row["currency"], 0) + row["count"]
            )
        for currency, values in summary.items():
            values["transaction_count"] = expense_counts.get(currency, 0)

    transactions = [
        {
            "id": row["id"],
            "date": row["transaction_date"],
            "amount": _number(row["amount"]),
            "currency": row["currency"],
            "description": row["description"],
            "merchant": row["merchant"],
            "category": row["category"] or "Uncategorized",
            "subcategory": row["subcategory"],
        }
        for row in transaction_rows
    ]
    categories = [
        {
            "category": row["category"],
            "currency": row["currency"],
            "amount": _number(row["amount"]),
            "count": row["count"],
        }
        for row in category_rows
    ]
    upcoming_events = [
        {
            "id": row["id"],
            "name": row["name"],
            "event_type": row["event_type"],
            "due_date": row["next_due_date"],
            "reminder_date": (
                date.fromisoformat(row["next_due_date"])
                - timedelta(days=row["lead_days"])
            ).isoformat(),
            "amount": _number(row["amount"]) if row["amount"] is not None else None,
            "currency": row["currency"],
        }
        for row in upcoming_rows
    ]
    return {
        "active_month": active_month,
        "available_months": months,
        "privacy_mode": "expenses_only" if hide_income else "standard",
        "summary": summary,
        "categories": categories,
        "transactions": transactions,
        "upcoming_events": upcoming_events,
        "demo": all(item["id"].startswith("demo-") for item in transactions)
        if transactions
        else False,
    }
