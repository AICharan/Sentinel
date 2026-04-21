# Codex Build And Review Guide

## Product Rules

- Do not log customer PII in server logs, trace payloads, or test output.
- Keep ETL files small, readable, and grep-friendly.
- All schema-changing admin operations must be transactional.
- All AI routes must support deterministic `mock` mode.
- All fix applications must snapshot first and run tests after.
- UI panels must not crash on failed API calls.
- Before a PR or demo, run `make seed`, `make test`, and verify `/admin`, `/user/1`, and `/user/2`.

## Implementation Guidance

- Prefer exact complete-file edits for ETL repair strategies.
- Keep column references explicit, for example `row["amount"]`, so blast-radius analysis can find them.
- Keep backend services composable and side-effect boundaries clear.
- Treat rollback as a first-class feature, not a demo flourish.
- Keep frontend states resilient: every panel needs loading, empty, and error rendering.

## Review Guidance

- Flag schema mutations that are not wrapped in a database transaction.
- Flag fixes that mutate files without creating a snapshot record first.
- Flag tests that rely on live AI providers rather than `mock` mode.
- Flag frontend components that assume successful API responses.
- Flag changes that make the ETL graph, trace, or demo scenarios less deterministic.
- Prefer small readable ETL edits over clever abstractions.
