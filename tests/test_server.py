import json
import threading
import calendar
from datetime import datetime, timedelta
from urllib.request import urlopen

from agent_finance.db import initialize_database
from agent_finance.demo import seed_demo
from agent_finance.server import create_server
from agent_finance.services import add_account, add_transaction


def running_server(database_path):
    server = create_server(database_path, host="127.0.0.1", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def get_json(port, path):
    with urlopen(f"http://127.0.0.1:{port}{path}") as response:
        return json.load(response)


def test_original_dashboard_compatibility_api_uses_demo_data(tmp_path):
    database_path = tmp_path / "demo.sqlite"
    initialize_database(database_path)
    seed_demo(database_path)
    server, thread = running_server(database_path)
    try:
        payload = get_json(server.server_address[1], "/api/data")
        assert payload["current_month"] == "2026-01"
        assert payload["income_summary"]["ordinary_ars"] is None
        assert payload["income_summary"]["total_ars"] == 2500000
        assert payload["current_month_summary"]["visible_spending_ars"] == 639800
        assert payload["current_month_summary"]["transaction_count"] == 5
        assert payload["monthly_cashflow"][0]["remaining_ars"] == 1860200
        monthly = payload["monthly_overview"][0]
        expected_status = (
            "partial" if monthly["month"] == datetime.now().strftime("%Y-%m") else "historical"
        )
        assert monthly == {
            "month": "2026-01",
            "status": expected_status,
            "accrued_expenses_ars": 639800,
            "transaction_count": 5,
            "category_count": 5,
            "top_categories": payload["monthly_expenses"][0]["top_categories"],
            "initial_hit_ars": None,
            "debit_expenses_ars": None,
            "debit_count": 5,
            "card_payment_ars": None,
            "card_payment_usd": None,
            "ordinary_income_ars": None,
            "extraordinary_income_ars": None,
            "total_income_ars": 2500000,
            "reserved_buffer_ars": None,
            "remaining_ars": 1860200,
            "liquid_after_expenses_ars": None,
            "remaining_pct": 74.4,
        }
        assert payload["closed_month"]["month"] == "2026-01"
        assert payload["closed_month"]["income_ars"] == 2500000
        assert payload["closed_month"]["end"] == "2026-01-31"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_monthly_overview_groups_multiple_synthetic_months(tmp_path):
    database_path = tmp_path / "demo.sqlite"
    initialize_database(database_path)
    seed_demo(database_path)
    add_transaction(
        database_path,
        account_id="demo-account-checking",
        transaction_date="2025-12-02",
        amount=2000000,
        currency="ARS",
        description="Synthetic prior-month income",
        category="Ingresos",
    )
    add_transaction(
        database_path,
        account_id="demo-account-checking",
        transaction_date="2025-12-05",
        amount=-400000,
        currency="ARS",
        description="Synthetic prior-month rent",
        category="Vivienda",
    )
    server, thread = running_server(database_path)
    try:
        payload = get_json(server.server_address[1], "/api/data")
        assert [row["month"] for row in payload["monthly_overview"]] == [
            "2026-01",
            "2025-12",
        ]
        prior = payload["monthly_overview"][1]
        assert prior["status"] == "historical"
        assert prior["accrued_expenses_ars"] == 400000
        assert prior["ordinary_income_ars"] is None
        assert prior["total_income_ars"] == 2000000
        assert prior["remaining_ars"] == 1600000
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_calendar_month_is_partial_and_closed_month_uses_its_own_income(tmp_path):
    database_path = tmp_path / "calendar.sqlite"
    initialize_database(database_path)
    account = add_account(
        database_path,
        name="Synthetic checking",
        account_type="checking",
        currency="ARS",
        institution="Synthetic Bank",
    )
    current_date = datetime.now().date().replace(day=1)
    prior_date = current_date - timedelta(days=1)
    for transaction_date, amount, description, category in (
        (current_date.isoformat(), 1000000, "Current synthetic income", "Ingresos"),
        (current_date.isoformat(), -100000, "Current synthetic expense", "Servicios"),
        (prior_date.isoformat(), 800000, "Prior synthetic income", "Ingresos"),
        (prior_date.isoformat(), -200000, "Prior synthetic expense", "Vivienda"),
    ):
        add_transaction(
            database_path,
            account_id=account["id"],
            transaction_date=transaction_date,
            amount=amount,
            currency="ARS",
            description=description,
            category=category,
        )
    server, thread = running_server(database_path)
    try:
        payload = get_json(server.server_address[1], "/api/data")
        assert payload["monthly_overview"][0]["status"] == "partial"
        assert payload["closed_month"]["month"] == prior_date.strftime("%Y-%m")
        assert payload["closed_month"]["income_ars"] == 800000
        assert payload["closed_month"]["total_ars"] == 200000
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_future_month_is_not_historical_or_selected_as_closed(tmp_path):
    database_path = tmp_path / "future.sqlite"
    initialize_database(database_path)
    account = add_account(
        database_path,
        name="Synthetic checking",
        account_type="checking",
        currency="ARS",
        institution="Synthetic Bank",
    )
    current_date = datetime.now().date().replace(day=1)
    prior_date = current_date - timedelta(days=1)
    future_date = (current_date + timedelta(days=32)).replace(day=1)
    for transaction_date, amount, description in (
        (prior_date.isoformat(), -200000, "Prior expense"),
        (current_date.isoformat(), -100000, "Current expense"),
        (future_date.isoformat(), -300000, "Future expense"),
    ):
        add_transaction(
            database_path,
            account_id=account["id"],
            transaction_date=transaction_date,
            amount=amount,
            currency="ARS",
            description=description,
            category="Synthetic",
        )
    server, thread = running_server(database_path)
    try:
        payload = get_json(server.server_address[1], "/api/data")
        statuses = {row["month"]: row["status"] for row in payload["monthly_overview"]}
        assert statuses[future_date.strftime("%Y-%m")] == "future"
        assert statuses[current_date.strftime("%Y-%m")] == "partial"
        assert statuses[prior_date.strftime("%Y-%m")] == "historical"
        assert payload["current_month"] == current_date.strftime("%Y-%m")
        assert payload["closed_month"]["month"] == prior_date.strftime("%Y-%m")
        last_day = calendar.monthrange(prior_date.year, prior_date.month)[1]
        assert payload["closed_month"]["end"] == prior_date.replace(day=last_day).isoformat()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_empty_database_does_not_fabricate_financial_components(tmp_path):
    database_path = tmp_path / "empty.sqlite"
    initialize_database(database_path)
    server, thread = running_server(database_path)
    try:
        payload = get_json(server.server_address[1], "/api/data")
        initial = payload["current_month_summary"]["initial_hit"]
        assert initial["available"] is False
        assert initial["rent_ars"] is None
        assert initial["expensas_ars"] is None
        assert initial["cards_ars"] is None
        assert initial["cards_usd"] is None
        assert initial["total_ars"] is None
        assert payload["income_summary"] == {
            "month": datetime.now().strftime("%Y-%m"),
            "ordinary_ars": None,
            "extraordinary_ars": None,
            "total_ars": 0,
            "reserved_buffer_ars": None,
            "operating_budget_ars": None,
        }
        assert payload["monthly_initial_hits"] == []
        assert payload["monthly_cashflow"] == []
        assert payload["closed_month"]["available"] is False
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_original_dashboard_expenses_only_api_redacts_direct_and_derived_income(tmp_path):
    database_path = tmp_path / "demo.sqlite"
    initialize_database(database_path)
    seed_demo(database_path)
    server, thread = running_server(database_path)
    try:
        payload = get_json(server.server_address[1], "/api/data?hide_income=true")
        assert payload["privacy_mode"] == "expenses_only"
        assert payload["income_ars"] is None
        assert payload["income_summary"]["ordinary_ars"] is None
        assert payload["current_month_summary"]["visible_spending_ars"] == 639800
        assert payload["current_month_summary"]["cashflow"] is None
        assert payload["monthly_cashflow"] == []
        assert payload["closed_month"]["income_ars"] is None
        assert payload["closed_month"]["income_pct"] is None
        assert all(item["income_pct"] is None for item in payload["monthly_expenses"])
        assert all(item["income_pct"] is None for item in payload["monthly_initial_hits"])
        assert payload["monthly_overview"][0]["accrued_expenses_ars"] == 639800
        assert payload["monthly_overview"][0]["ordinary_income_ars"] is None
        assert payload["monthly_overview"][0]["remaining_ars"] is None
        assert payload["monthly_overview"][0]["liquid_after_expenses_ars"] is None
        due_dates = get_json(
            server.server_address[1], "/api/due_dates?hide_income=true"
        )
        assert all(item["kind"] != "income" for item in due_dates)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_page_preserves_original_dashboard_and_adds_privacy_control(tmp_path):
    database_path = tmp_path / "demo.sqlite"
    initialize_database(database_path)
    seed_demo(database_path)
    server, thread = running_server(database_path)
    try:
        port = server.server_address[1]
        with urlopen(f"http://127.0.0.1:{port}/") as response:
            page = response.read().decode("utf-8")
            csp = response.headers["Content-Security-Policy"]
        assert "finanzas_personales" in page
        assert "cashflow dashboard" in page
        assert 'data-tab="tarjetas"' in page
        assert 'data-tab="documentos"' in page
        assert 'id="incomePrivacy"' in page
        assert "Solo gastos" in page
        assert 'id="monthlyOverview"' in page
        assert "resumen agrupado por mes" in page
        assert "Solo gastos oculta ingreso, remanente, reserva y liquidez" in page
        assert '<script src="/app.js" defer></script>' in page
        assert "fonts.googleapis.com" not in page
        assert "script-src 'self'" in csp
        assert "script-src 'self' 'unsafe-inline'" not in csp
        with urlopen(f"http://127.0.0.1:{port}/app.js") as response:
            script = response.read().decode("utf-8")
        assert "financeHideIncome" in script
        assert "hide_income=${HIDE_INCOME}" in script
        assert "HIDE_INCOME?'••••••'" in script
        assert "function renderMonthlyOverview" in script
        assert "function sanitizeHtml" in script
        assert "#documents .table{width:100%;table-layout:fixed}" in page
        assert "overflow-wrap:anywhere" in page
        assert ("mati" + "as") not in page.lower()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
