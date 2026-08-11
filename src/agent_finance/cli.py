"""Machine-friendly command line interface for finance agents."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any, Sequence

from .db import CURRENT_SCHEMA_VERSION, initialize_database
from .demo import seed_demo
from .server import run_server
from .services import (
    add_account,
    add_event,
    add_transaction,
    get_month_summary,
    get_upcoming_events,
)


def _leaf_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--db", default=os.environ.get("FINANCE_DB"))
    parser.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    return parser


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="finance")
    commands = parser.add_subparsers(dest="command", required=True)
    leaf = _leaf_parser()

    commands.add_parser("init", parents=[leaf], help="initialize or migrate a database")

    dashboard = commands.add_parser("dashboard", parents=[leaf], help="run the local dashboard")
    dashboard.add_argument("--host", default=os.environ.get("FINANCE_HOST", "127.0.0.1"))
    dashboard.add_argument("--port", type=int, default=int(os.environ.get("FINANCE_PORT", "8321")))

    demo = commands.add_parser("demo", help="manage synthetic demo data")
    demo_commands = demo.add_subparsers(dest="demo_command", required=True)
    demo_commands.add_parser("seed", parents=[leaf], help="seed deterministic demo data")

    month = commands.add_parser("month", help="query monthly finances")
    month_commands = month.add_subparsers(dest="month_command", required=True)
    summary = month_commands.add_parser("summary", parents=[leaf])
    summary.add_argument("--month", required=True)

    account = commands.add_parser("account", help="manage finance accounts")
    account_commands = account.add_subparsers(dest="account_command", required=True)
    account_add = account_commands.add_parser("add", parents=[leaf])
    account_add.add_argument("--name", required=True)
    account_add.add_argument("--type", dest="account_type", required=True)
    account_add.add_argument("--currency", required=True)
    account_add.add_argument("--institution")
    account_add.add_argument("--idempotency-key")

    transaction = commands.add_parser("transaction", help="manage transactions")
    transaction_commands = transaction.add_subparsers(
        dest="transaction_command", required=True
    )
    transaction_add = transaction_commands.add_parser("add", parents=[leaf])
    transaction_add.add_argument("--account-id", required=True)
    transaction_add.add_argument("--date", required=True)
    transaction_add.add_argument("--amount", required=True, type=float)
    transaction_add.add_argument("--currency", required=True)
    transaction_add.add_argument("--description", required=True)
    transaction_add.add_argument("--merchant")
    transaction_add.add_argument("--category")
    transaction_add.add_argument("--subcategory")
    transaction_add.add_argument("--exclude", action="store_true")
    transaction_add.add_argument("--document-id")
    transaction_add.add_argument("--idempotency-key")

    event = commands.add_parser("event", help="manage financial events")
    event_commands = event.add_subparsers(dest="event_command", required=True)
    event_add = event_commands.add_parser("add", parents=[leaf])
    event_add.add_argument("--name", required=True)
    event_add.add_argument("--type", dest="event_type", required=True)
    event_add.add_argument("--schedule", required=True)
    event_add.add_argument("--due", required=True)
    event_add.add_argument("--amount", type=float)
    event_add.add_argument("--currency")
    event_add.add_argument("--lead-days", type=int, default=0)
    event_add.add_argument("--notes")
    event_add.add_argument("--idempotency-key")

    upcoming = event_commands.add_parser("upcoming", parents=[leaf])
    upcoming.add_argument("--from-date", required=True)
    upcoming.add_argument("--days", type=int, default=30)
    return parser


def _database_path(value: str | None) -> Path:
    if not value:
        raise ValueError("database path is required: use --db or FINANCE_DB")
    return Path(value)


def _dispatch(args: argparse.Namespace) -> Any:
    database_path = _database_path(args.db)
    if args.command == "init":
        initialize_database(database_path)
        return {"database": str(database_path), "schema_version": CURRENT_SCHEMA_VERSION}
    if args.command == "dashboard":
        initialize_database(database_path)
        run_server(database_path, host=args.host, port=args.port)
        return {"database": str(database_path), "host": args.host, "port": args.port}
    if args.command == "demo" and args.demo_command == "seed":
        return seed_demo(database_path)
    if args.command == "month" and args.month_command == "summary":
        return get_month_summary(database_path, args.month)
    if args.command == "account" and args.account_command == "add":
        return add_account(
            database_path,
            name=args.name,
            account_type=args.account_type,
            currency=args.currency,
            institution=args.institution,
            idempotency_key=args.idempotency_key,
        )
    if args.command == "transaction" and args.transaction_command == "add":
        return add_transaction(
            database_path,
            account_id=args.account_id,
            transaction_date=args.date,
            amount=args.amount,
            currency=args.currency,
            description=args.description,
            merchant=args.merchant,
            category=args.category,
            subcategory=args.subcategory,
            excluded_from_expenses=args.exclude,
            document_id=args.document_id,
            idempotency_key=args.idempotency_key,
        )
    if args.command == "event" and args.event_command == "add":
        return add_event(
            database_path,
            name=args.name,
            event_type=args.event_type,
            schedule_kind=args.schedule,
            next_due_date=args.due,
            amount=args.amount,
            currency=args.currency,
            lead_days=args.lead_days,
            notes=args.notes,
            idempotency_key=args.idempotency_key,
        )
    if args.command == "event" and args.event_command == "upcoming":
        return get_upcoming_events(
            database_path, from_date=args.from_date, days=args.days
        )
    raise ValueError("unsupported command")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        data = _dispatch(args)
    except (ValueError, sqlite3.Error) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps({"ok": True, "data": data}, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
