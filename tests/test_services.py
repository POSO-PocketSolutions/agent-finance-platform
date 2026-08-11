from agent_finance.db import initialize_database
from agent_finance.demo import seed_demo
from agent_finance.services import (
    add_account,
    add_event,
    add_transaction,
    get_month_summary,
    get_upcoming_events,
)


def test_get_month_summary_separates_currencies_and_internal_transfers(tmp_path):
    database_path = tmp_path / "demo.sqlite"
    initialize_database(database_path)
    seed_demo(database_path)

    summary = get_month_summary(database_path, "2026-01")

    assert summary == {
        "month": "2026-01",
        "currencies": {
            "ARS": {
                "income": 2500000,
                "expenses": 639800,
                "net": 1860200,
                "transaction_count": 6,
            },
            "USD": {
                "income": 0,
                "expenses": 0,
                "net": 0,
                "transaction_count": 0,
            },
        },
    }


def test_add_transaction_returns_record_and_is_idempotent(tmp_path):
    database_path = tmp_path / "finance.sqlite"
    initialize_database(database_path)
    seed_demo(database_path)

    first = add_transaction(
        database_path,
        account_id="demo-account-checking",
        transaction_date="2026-02-03",
        amount=-4200,
        currency="ars",
        description="Bus ticket",
        category="Transport",
        idempotency_key="example-import:row-42",
    )
    second = add_transaction(
        database_path,
        account_id="demo-account-checking",
        transaction_date="2026-02-03",
        amount=-4200,
        currency="ARS",
        description="Bus ticket",
        category="Transport",
        idempotency_key="example-import:row-42",
    )

    assert second["id"] == first["id"]
    assert first["created"] is True
    assert second["created"] is False
    assert first["currency"] == "ARS"
    assert first["amount"] == -4200
    from agent_finance.db import connect
    with connect(database_path) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM transactions WHERE idempotency_key=?",
            ("example-import:row-42",),
        ).fetchone()[0] == 1


def test_get_upcoming_events_returns_due_and_reminder_dates(tmp_path):
    database_path = tmp_path / "demo.sqlite"
    initialize_database(database_path)
    seed_demo(database_path)

    events = get_upcoming_events(database_path, from_date="2026-02-01", days=7)

    assert [event["name"] for event in events] == [
        "Sueldo mensual",
        "Alquiler del departamento",
    ]
    assert events[0]["due_date"] == "2026-02-02"
    assert events[0]["reminder_date"] == "2026-02-02"
    assert events[1]["due_date"] == "2026-02-05"
    assert events[1]["reminder_date"] == "2026-02-02"


def test_add_event_creates_monthly_schedule_and_handles_retries(tmp_path):
    database_path = tmp_path / "finance.sqlite"
    initialize_database(database_path)

    first = add_event(
        database_path,
        name="Internet bill",
        event_type="payment",
        schedule_kind="monthly",
        next_due_date="2026-03-12",
        amount=35000,
        currency="ars",
        lead_days=4,
        idempotency_key="example:event:internet",
    )
    second = add_event(
        database_path,
        name="Internet bill",
        event_type="payment",
        schedule_kind="monthly",
        next_due_date="2026-03-12",
        amount=35000,
        currency="ARS",
        lead_days=4,
        idempotency_key="example:event:internet",
    )

    assert first["created"] is True
    assert second["created"] is False
    assert second["id"] == first["id"]
    assert first["day_of_month"] == 12
    assert first["currency"] == "ARS"


def test_add_account_normalizes_currency_and_prevents_duplicate_identity(tmp_path):
    database_path = tmp_path / "finance.sqlite"
    initialize_database(database_path)

    first = add_account(
        database_path,
        name="Main checking",
        account_type="checking",
        currency="ars",
        institution="Example Bank",
        idempotency_key="example:account:main",
    )
    second = add_account(
        database_path,
        name="Main checking",
        account_type="checking",
        currency="ARS",
        institution="Example Bank",
        idempotency_key="example:account:main",
    )

    assert first["created"] is True
    assert second["created"] is False
    assert second["id"] == first["id"]
    assert first["currency"] == "ARS"
