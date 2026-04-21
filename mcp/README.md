# ETL Copilot MCP Server

This MCP server exposes ETL inspection and remediation-adjacent tools for Codex and partner teams.

## Tools

- `get_pipeline_graph()`
- `get_source_schema()`
- `analyze_static_blast_radius(change_json)`
- `run_pipeline_tests()`
- `list_snapshot_records()`
- `rollback_snapshot(snapshot_id)`

## Run

```powershell
make mcp
```

## Partner Adaptation

This lightweight server is intended as an adoption proof point:

- Replace `pipeline_dag.yaml` parsing with dbt manifests or Airflow DAG metadata
- Replace SQLite schema inspection with Snowflake, Databricks, or warehouse catalog lookups
- Keep the same tool contract so Codex can inspect blast radius and run tests across enterprise pipelines
- Package the MCP config with the repo skill and plugin scaffold for repeatable rollout
