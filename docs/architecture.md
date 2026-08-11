# Architecture

## Goal

Allow a person to give Hermes Agent, Claude Code, OpenCode, or another MCP-capable agent a private finance workspace that the agent can install, query, update, and automate without depending on a proprietary chat interface.

## Design principles

1. **The agent is a client, not the database.** Financial state lives in SQLite and is updated through deterministic application services.
2. **One core, multiple interfaces.** Dashboard, CLI, MCP, and scheduled tasks call the same Python service layer.
3. **Local-first and private by default.** No telemetry and no external sync unless the user configures it.
4. **Source traceability.** Imported transactions and obligations may reference a source document and import run.
5. **Safe writes.** Mutating commands validate input, support idempotency keys, and return the resulting record as JSON.
6. **Agent-neutral automation.** Events are stored in the app. Hermes cron, system cron, or another scheduler can invoke the same event runner.

## Components

### 1. Finance core

Python package containing:

- SQLite schema and migrations;
- transactions, accounts, income, obligations, recurring events, and documents;
- monthly summaries and projections;
- import provenance and duplicate prevention;
- event expansion and due-date calculations.

No HTTP, MCP, or agent-specific logic belongs in this layer.

### 2. CLI contract

The command `finance` is the stable interface available to every coding agent.

Examples:

```bash
finance init --db ./data/finance.sqlite
finance demo seed --db ./data/demo.sqlite
finance transaction add --date 2026-01-10 --amount -12500 --currency ARS --category Groceries --json
finance event add --name Rent --schedule monthly --day 5 --amount 500000 --currency ARS --json
finance event upcoming --days 30 --json
finance month summary --month 2026-01 --json
```

Rules:

- machine-readable commands support `--json`;
- errors use non-zero exit codes and structured JSON;
- the database path is explicit or provided by `FINANCE_DB`;
- no command silently opens a real database from a hardcoded home path.

### 3. Dashboard and HTTP API

The browser dashboard is a presentation layer over the core. The first public version includes:

- month selector;
- income and expense summary;
- categories and transactions;
- upcoming obligations and recurring events;
- ARS and USD support;
- clear demo-data banner;
- expenses-only privacy mode that omits income values and records from the HTTP payload;
- browser preference persistence for safer screen recording;
- no endpoint that exposes arbitrary filesystem paths.

### 4. MCP server

A local stdio MCP server wraps the same core services. Planned tools:

- `finance_get_month_summary`
- `finance_list_transactions`
- `finance_add_transaction`
- `finance_list_events`
- `finance_add_event`
- `finance_mark_event_paid`
- `finance_get_upcoming`
- `finance_import_file`

This is the preferred cross-agent integration because Hermes, Claude, OpenCode, and other MCP clients can discover tools without learning shell syntax.

### 5. Event model and automation

An event describes a future or recurring financial fact:

- payment due;
- expected income;
- card closing or due date;
- insurance premium;
- subscription renewal;
- savings transfer;
- reconciliation reminder.

Events are stored independently of the scheduler. A scheduler invokes:

```bash
finance event run-due --json
```

The runner is idempotent, so repeated executions do not duplicate occurrences or notifications.

#### Hermes adapter

The Hermes skill will:

1. initialize the local database;
2. configure the finance MCP server;
3. create an optional daily cron job with the project working directory;
4. deliver upcoming-event summaries to the user's chosen Hermes channel.

#### Other agents

- Claude Code/OpenCode can use the MCP server directly.
- Any environment can run the CLI from system cron, Task Scheduler, CI, or another automation service.

## Repository boundary

Public repository:

```text
src/                 application code
tests/               automated tests
migrations/          versioned database schema
examples/            synthetic input examples
scripts/seed_demo.py deterministic demo data
integrations/hermes/ Hermes skill and installer
AGENTS.md             portable agent instructions
docs/                 architecture, privacy, usage
```

Never committed:

```text
*.sqlite*
documents/
imports/private/
reports/private/
.env
credentials or tokens
bank statements, receipts, policies, contracts
real names, addresses, account numbers, salaries, or balances
```

## Security boundary

- Bind the dashboard to `127.0.0.1` by default.
- Require explicit configuration to expose it on a LAN.
- Serve documents only from a configured sandbox directory.
- Reject paths escaping that directory.
- Never let MCP tools execute arbitrary SQL.
- Validate currencies, dates, schedules, and amounts.
- Back up before migrations and destructive operations.
- Secret and PII scans run in CI before publication.

## MVP milestones

1. Clean repository, package metadata, schema migration, and deterministic demo seed.
2. Core transaction and event services with tests.
3. JSON CLI.
4. Sanitized dashboard using only demo data.
5. MCP server exposing the supported service methods.
6. Hermes skill and optional cron setup.
7. Installation documentation and end-to-end tests.
8. Public GitHub release, followed by the YouTube demo.
