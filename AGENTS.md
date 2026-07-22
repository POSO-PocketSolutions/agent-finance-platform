# Agent instructions

This is a privacy-first personal finance application intended for Hermes Agent, Claude Code, OpenCode, and other agents.

## Non-negotiable privacy rules

- Never copy files or values from a user's existing finance directory into this repository.
- Never commit SQLite databases, statements, receipts, screenshots, reports, credentials, tokens, addresses, account numbers, or real financial values.
- Use synthetic names and amounts in tests, examples, screenshots, and videos.
- Replace any discovered secret with `[REDACTED]` in reports; do not repeat it.

## Architecture rules

- Put business logic in the finance core, not in HTTP, CLI, MCP, or scheduler adapters.
- CLI and MCP must call the same service functions.
- All mutating operations must be validated, transactional, and idempotent where retries are possible.
- Never expose arbitrary SQL or unrestricted filesystem access to an agent.
- Keep `FINANCE_DB` explicit and configurable.
- Bind network services to localhost by default.

## Development workflow

- Use test-first development for behavior changes.
- Run the focused test, then the complete test suite.
- Run privacy and secret scans before every release.
- Keep JSON interfaces backward compatible or document a version change.

## Intended agent workflows

Agents should be able to:

1. initialize a private database;
2. add or import transactions with provenance;
3. create recurring or one-shot financial events;
4. query monthly summaries and upcoming obligations;
5. run due events safely from an external scheduler;
6. explain every number by linking it to stored records and sources.
