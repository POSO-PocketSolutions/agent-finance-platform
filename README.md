# Agent Finance Dashboard

> Privacy-first personal finance dashboard designed to be operated by AI agents.

This repository is the clean, public-facing implementation. It never contains a user's real database, statements, receipts, credentials, or personal financial values.

## Product direction

- **Agent-neutral core:** deterministic CLI and JSON contracts.
- **Best experience with Hermes Agent:** installable skill plus scheduled reminders.
- **Compatible with Claude Code and OpenCode:** `AGENTS.md`, CLI, and MCP tools.
- **Local-first:** SQLite remains on the user's machine.
- **Traceable:** imported records can point back to their source document.

## Planned interfaces

```text
Human browser ──► dashboard/API ──► finance core ──► SQLite
Agent CLI ──────► JSON CLI ───────► finance core ──► SQLite
Any MCP agent ─► MCP server ──────► finance core ──► SQLite
Scheduler ─────► event runner ────► finance core ──► notifications
```

## Current capabilities

The public core is executable and currently supports:

- versioned SQLite migrations;
- deterministic synthetic demo data;
- retry-safe account, transaction, and event creation;
- monthly summaries separated by currency;
- upcoming-event queries with reminder dates;
- a JSON CLI intended for agents and scripts.

## Local CLI quick start

Run from the repository root:

```bash
python -m pip install -e .
finance demo seed --db ./data/demo.sqlite
finance month summary --db ./data/demo.sqlite --month 2026-01
finance event upcoming --db ./data/demo.sqlite --from-date 2026-02-01 --days 30
```

Create a private workspace:

```bash
finance init --db ./data/finance.sqlite
finance account add --db ./data/finance.sqlite \
  --name "Main checking" --type checking --currency ARS \
  --idempotency-key "account:main"
```

Every successful command returns:

```json
{"ok": true, "data": {}}
```

Validation and database failures return structured JSON on stderr with exit code `2`.

See [`docs/architecture.md`](docs/architecture.md).
