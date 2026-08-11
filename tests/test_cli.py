import json

from agent_finance.cli import main


def test_cli_seeds_demo_and_returns_month_summary_as_json(tmp_path, capsys):
    database_path = tmp_path / "demo.sqlite"

    assert main(["demo", "seed", "--db", str(database_path)]) == 0
    seed_output = json.loads(capsys.readouterr().out)
    assert seed_output["ok"] is True
    assert seed_output["data"] == {"accounts": 3, "transactions": 8, "events": 3}

    assert main(
        ["month", "summary", "--db", str(database_path), "--month", "2026-01"]
    ) == 0
    summary_output = json.loads(capsys.readouterr().out)
    assert summary_output["ok"] is True
    assert summary_output["data"]["currencies"]["ARS"]["expenses"] == 639800


def test_cli_adds_account_for_future_transactions(tmp_path, capsys):
    database_path = tmp_path / "finance.sqlite"
    assert main(["init", "--db", str(database_path)]) == 0
    capsys.readouterr()

    assert main(
        [
            "account",
            "add",
            "--db",
            str(database_path),
            "--name",
            "Main checking",
            "--type",
            "checking",
            "--currency",
            "ars",
            "--institution",
            "Example Bank",
            "--idempotency-key",
            "example:account:main",
        ]
    ) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["data"]["currency"] == "ARS"
    assert output["data"]["created"] is True


def test_cli_dashboard_binds_to_localhost_by_default(tmp_path, monkeypatch, capsys):
    database_path = tmp_path / "demo.sqlite"
    calls = []

    monkeypatch.setattr(
        "agent_finance.cli.run_server",
        lambda database_path, host, port: calls.append((database_path, host, port)),
    )

    assert main(["dashboard", "--db", str(database_path), "--port", "9001"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["ok"] is True
    assert calls == [(database_path, "127.0.0.1", 9001)]


def test_cli_adds_event_and_lists_it_as_upcoming(tmp_path, capsys):
    database_path = tmp_path / "finance.sqlite"
    assert main(["init", "--db", str(database_path)]) == 0
    capsys.readouterr()

    assert main(
        [
            "event",
            "add",
            "--db",
            str(database_path),
            "--name",
            "Insurance renewal",
            "--type",
            "renewal",
            "--schedule",
            "yearly",
            "--due",
            "2027-06-10",
            "--amount",
            "99.5",
            "--currency",
            "USD",
            "--lead-days",
            "30",
            "--idempotency-key",
            "example:event:insurance",
        ]
    ) == 0
    added = json.loads(capsys.readouterr().out)
    assert added["data"]["month_of_year"] == 6

    assert main(
        [
            "event",
            "upcoming",
            "--db",
            str(database_path),
            "--from-date",
            "2027-06-01",
            "--days",
            "15",
        ]
    ) == 0
    upcoming = json.loads(capsys.readouterr().out)
    assert [item["name"] for item in upcoming["data"]] == ["Insurance renewal"]
