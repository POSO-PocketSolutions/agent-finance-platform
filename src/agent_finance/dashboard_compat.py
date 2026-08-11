"""Compatibility adapter for the original personal-finance dashboard UI."""

from __future__ import annotations

from calendar import monthrange
from datetime import datetime
from pathlib import Path
from typing import Any

from .db import connect


def _number(value: Any) -> int | float:
    number = float(value or 0)
    return int(number) if number.is_integer() else round(number, 2)


def _categories(connection: Any, month: str) -> list[dict[str, Any]]:
    rows = connection.execute(
        """
        SELECT COALESCE(category, 'Sin categoría') category,
               SUM(-amount) ars, COUNT(*) count
        FROM transactions
        WHERE substr(transaction_date,1,7)=? AND currency='ARS'
          AND amount<0 AND excluded_from_expenses=0
        GROUP BY category HAVING ars>0 ORDER BY ars DESC
        """,
        (month,),
    ).fetchall()
    return [
        {"category": r["category"], "ars": _number(r["ars"]), "count": r["count"]}
        for r in rows
    ]


def get_categories(database_path: str | Path, month: str) -> list[dict[str, Any]]:
    with connect(database_path) as connection:
        return _categories(connection, month)


def get_transactions(
    database_path: str | Path, month: str, category: str | None = None
) -> list[dict[str, Any]]:
    with connect(database_path) as connection:
        rows = connection.execute(
            """
            SELECT id, transaction_date, description, merchant, category, subcategory,
                   amount, currency, document_id
            FROM transactions
            WHERE substr(transaction_date,1,7)=? AND amount<0
              AND excluded_from_expenses=0 AND (? IS NULL OR category=?)
            ORDER BY transaction_date DESC, ABS(amount) DESC LIMIT 500
            """,
            (month, category, category),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "transaction_date": r["transaction_date"],
            "description_raw": r["description"],
            "merchant": r["merchant"],
            "category": r["category"],
            "subcategory": r["subcategory"],
            "amount": _number(r["amount"]),
            "currency": r["currency"],
            "payment_method": None,
            "notes": None,
            "document_id": r["document_id"],
            "filename": None,
            "doc_type": None,
        }
        for r in rows
    ]


def get_data(database_path: str | Path, hide_income: bool = False) -> dict[str, Any]:
    """Return the data contract consumed by the user's original dashboard."""
    with connect(database_path) as connection:
        months = [
            r[0]
            for r in connection.execute(
                "SELECT DISTINCT substr(transaction_date,1,7) month "
                "FROM transactions ORDER BY month DESC"
            )
        ]
        calendar_month = datetime.now().strftime("%Y-%m")
        non_future_months = [month for month in months if month <= calendar_month]
        active_month = (
            calendar_month
            if calendar_month in months
            else (non_future_months[0] if non_future_months else calendar_month)
        )
        monthly = []
        for month in months:
            totals = connection.execute(
                """
                SELECT
                  COALESCE(SUM(CASE WHEN amount>0 AND COALESCE(category,'') NOT IN ('Internal transfer','Transferencia interna') THEN amount ELSE 0 END),0) income,
                  COALESCE(SUM(CASE WHEN amount<0 AND excluded_from_expenses=0 THEN -amount ELSE 0 END),0) expenses,
                  COUNT(CASE WHEN amount<0 AND excluded_from_expenses=0 THEN 1 END) expense_count
                FROM transactions WHERE substr(transaction_date,1,7)=? AND currency='ARS'
                """,
                (month,),
            ).fetchone()
            monthly.append(
                {
                    "month": month,
                    "income": _number(totals["income"]),
                    "expenses": _number(totals["expenses"]),
                    "expense_count": totals["expense_count"],
                    "categories": _categories(connection, month),
                }
            )
        events = connection.execute(
            "SELECT * FROM events WHERE status='active' ORDER BY next_due_date, name"
        ).fetchall()
        services = connection.execute(
            """
            SELECT substr(transaction_date,1,7) month,
                   COALESCE(subcategory,merchant,'Servicio') service, merchant,
                   SUM(-amount) ars, COUNT(*) count
            FROM transactions
            WHERE currency='ARS' AND amount<0 AND excluded_from_expenses=0
              AND category='Servicios'
            GROUP BY month,service,merchant ORDER BY month DESC,ars DESC
            """
        ).fetchall()

    current = next((item for item in monthly if item["month"] == active_month), None) or {
        "month": active_month,
        "income": 0,
        "expenses": 0,
        "expense_count": 0,
        "categories": [],
    }
    income, expenses = current["income"], current["expenses"]
    remaining = _number(income - expenses)
    income_summary = {
        "month": active_month,
        "ordinary_ars": None,
        "extraordinary_ars": None,
        "total_ars": income,
        "reserved_buffer_ars": None,
        "operating_budget_ars": None,
    }
    monthly_expenses = []
    monthly_initial_hits = []
    monthly_cashflow = []
    monthly_overview = []
    for item in monthly:
        month_income = item["income"]
        month_expenses = item["expenses"]
        month_remaining = _number(month_income - month_expenses)
        initial_item = {
            "month": item["month"],
            "available": False,
            "rent_ars": None,
            "expensas_ars": None,
            "cards_ars": None,
            "cards_usd": None,
            "statement_count": None,
            "total_ars": None,
            "income_pct": None,
        }
        cashflow_item = {
            "month": item["month"],
            "income_ars": month_income,
            "ordinary_income_ars": None,
            "extraordinary_income_ars": None,
            "total_income_ars": month_income,
            "reserved_buffer_ars": None,
            "debit_expenses_ars": month_expenses,
            "debit_count": item["expense_count"],
            "card_payment_ars": None,
            "card_payment_usd": None,
            "remaining_ars": month_remaining,
            "liquid_after_expenses_ars": None,
            "remaining_pct": round(month_remaining / month_income * 100, 1)
            if month_income
            else None,
        }
        expense_item = {
            "month": item["month"],
            "total_ars": month_expenses,
            "transaction_count": item["expense_count"],
            "income_pct": round(month_expenses / month_income * 100, 1)
            if month_income
            else None,
            "category_count": len(item["categories"]),
            "top_categories": item["categories"][:6],
        }
        monthly_expenses.append(expense_item)
        monthly_initial_hits.append(initial_item)
        monthly_cashflow.append(cashflow_item)
        monthly_overview.append(
            {
                "month": item["month"],
                "status": (
                    "partial"
                    if item["month"] == calendar_month
                    else ("historical" if item["month"] < calendar_month else "future")
                ),
                "accrued_expenses_ars": month_expenses,
                "transaction_count": item["expense_count"],
                "category_count": len(item["categories"]),
                "top_categories": item["categories"][:6],
                "initial_hit_ars": None,
                "debit_expenses_ars": None,
                "debit_count": item["expense_count"],
                "card_payment_ars": None,
                "card_payment_usd": None,
                "ordinary_income_ars": None,
                "extraordinary_income_ars": None,
                "total_income_ars": month_income,
                "reserved_buffer_ars": None,
                "remaining_ars": month_remaining,
                "liquid_after_expenses_ars": None,
                "remaining_pct": cashflow_item["remaining_pct"],
            }
        )
    initial = next(
        (item for item in monthly_initial_hits if item["month"] == active_month), None
    ) or {
        "month": active_month,
        "available": False,
        "rent_ars": None,
        "expensas_ars": None,
        "cards_ars": None,
        "cards_usd": None,
        "statement_count": None,
        "total_ars": None,
        "income_pct": None,
    }
    cashflow = next(
        (item for item in monthly_cashflow if item["month"] == active_month), None
    ) or {
        "month": active_month,
        "income_ars": income,
        "ordinary_income_ars": None,
        "extraordinary_income_ars": None,
        "total_income_ars": income,
        "reserved_buffer_ars": None,
        "debit_expenses_ars": expenses,
        "debit_count": current["expense_count"],
        "card_payment_ars": None,
        "card_payment_usd": None,
        "remaining_ars": remaining,
        "liquid_after_expenses_ars": None,
        "remaining_pct": round(remaining / income * 100, 1) if income else None,
    }
    closed_index = next(
        (
            index
            for index, item in enumerate(monthly_overview)
            if item["status"] == "historical"
        ),
        None,
    )
    closed = monthly_expenses[closed_index] if closed_index is not None else {
        "month": active_month,
        "total_ars": 0,
        "income_pct": None,
        "category_count": 0,
        "top_categories": [],
    }
    closed_income = monthly[closed_index]["income"] if closed_index is not None else None
    due_dates = []
    subscriptions = []
    recurring = []
    for event in events:
        if hide_income and event["event_type"] == "income":
            continue
        ars = _number(event["amount"]) if event["currency"] == "ARS" else 0
        usd = _number(event["amount"]) if event["currency"] == "USD" else 0
        due_dates.append(
            {
                "kind": event["event_type"],
                "name": event["name"],
                "institution": None,
                "due_date": event["next_due_date"],
                "closing_date": None,
                "period": event["next_due_date"][:7],
                "amount_ars": ars,
                "amount_usd": usd,
                "confidence": "confirmed",
                "status": "pendiente",
                "notes": event["notes"],
                "payable": 0 if event["event_type"] == "income" else 1,
            }
        )
        item = {
            "name": event["name"],
            "beneficiary": None,
            "category": event["event_type"],
            "subcategory": event["schedule_kind"],
            "amount": _number(event["amount"]),
            "amount_ars": ars,
            "amount_usd": usd,
            "currency": event["currency"],
            "notes": event["notes"],
        }
        if event["event_type"] == "renewal":
            subscriptions.append(item)
        if event["event_type"] in {"payment", "renewal"}:
            recurring.append(item)

    payload: dict[str, Any] = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "current_month": active_month,
        "income_ars": income,
        "income_summary": income_summary,
        "privacy_mode": "expenses_only" if hide_income else "standard",
        "cards_due_current": [],
        "due_dates": due_dates,
        "fx": {"latest_official": None, "monthly_official": []},
        "months": months or [active_month],
        "monthly_overview": monthly_overview,
        "monthly_expenses": monthly_expenses,
        "monthly_initial_hits": monthly_initial_hits,
        "monthly_cashflow": monthly_cashflow,
        "current_month_summary": {
            "month": active_month,
            "visible_spending_ars": expenses,
            "transaction_count": current["expense_count"],
            "category_count": len(current["categories"]),
            "top_categories": current["categories"][:6],
            "initial_hit": initial,
            "cashflow": cashflow,
            "income": income_summary,
            "status": "partial" if active_month == calendar_month else "historical",
        },
        "closed_month": {
            **closed,
            "available": closed_index is not None,
            "start": f"{closed['month']}-01",
            "end": f"{closed['month']}-{monthrange(*map(int, closed['month'].split('-')))[1]:02d}",
            "income_ars": closed_income,
        },
        "subscriptions": subscriptions,
        "subs_ars": sum(x["amount_ars"] for x in subscriptions),
        "subs_usd": sum(x["amount_usd"] for x in subscriptions),
        "recurring_expenses": recurring,
        "insurance_policies": [],
        "rent_history": [],
        "future_installments": [],
        "services_summary": [
            {
                "month": x["month"],
                "service": x["service"],
                "merchant": x["merchant"],
                "ars": _number(x["ars"]),
                "count": x["count"],
            }
            for x in services
        ],
        "receipts": [],
        "demo": True,
    }
    if hide_income:
        payload["income_ars"] = None
        redacted_income = {k: (active_month if k == "month" else None) for k in income_summary}
        payload["income_summary"] = redacted_income
        payload["monthly_cashflow"] = []
        payload["current_month_summary"]["cashflow"] = None
        payload["current_month_summary"]["income"] = redacted_income
        payload["closed_month"]["income_ars"] = None
        payload["closed_month"]["income_pct"] = None
        for item in payload["monthly_expenses"]:
            item["income_pct"] = None
        for item in payload["monthly_initial_hits"]:
            item["income_pct"] = None
        for item in payload["monthly_overview"]:
            for field in (
                "ordinary_income_ars",
                "extraordinary_income_ars",
                "total_income_ars",
                "reserved_buffer_ars",
                "remaining_ars",
                "liquid_after_expenses_ars",
                "remaining_pct",
            ):
                item[field] = None
    return payload
