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

## Status

Architecture and privacy boundary defined. The executable demo implementation is the next milestone.

See [`docs/architecture.md`](docs/architecture.md).
