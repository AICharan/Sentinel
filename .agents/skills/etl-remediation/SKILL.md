---
name: etl-remediation
description: Use this skill for ETL schema changes, blast-radius analysis, pipeline repair, fix strategy generation, snapshot and rollback workflows, and demo-readiness updates for ETL Copilot style projects.
---

# ETL Remediation

## Workflow

1. Inspect `backend/etl/pipeline_dag.yaml` first.
2. Identify the changed table or column and walk all downstream nodes.
3. Search ETL files for explicit references such as `row["amount"]`.
4. Prefer small readable ETL edits over broad abstractions.
5. Generate three fix strategies when requested:
   - `PROPAGATE`
   - `ALIAS`
   - `ENFORCE`
6. Snapshot ETL files before applying any fix.
7. Run `make test` after applying or rolling back changes.
8. Update `demo/SCENARIOS.md`, `demo/demo_script.md`, and `demo/pitch.md` when the demo narrative changes.

## Guardrails

- Mock AI mode must remain deterministic.
- Keep ETL stages grep-friendly so static analysis works.
- Never mutate ETL files without recording a snapshot.
- Rollback must restore exact ETL file contents, not synthetic approximations.
