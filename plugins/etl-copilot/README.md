# ETL Copilot Plugin Scaffold

This plugin scaffold shows how a partner could package:

- the `etl-remediation` skill
- MCP server configuration for ETL inspection and rollback
- project-specific review rules
- setup scripts and demo-readiness checks

Suggested production packaging:

1. Include `.agents/skills/etl-remediation/`
2. Include `mcp/etl_copilot_mcp.py` and environment-specific configuration
3. Add repo review policies from `AGENTS.md`
4. Add partner setup hooks for dbt, Airflow, Snowflake, Databricks, or internal catalogs

This scaffold is local and intentionally lightweight. It is designed for demo reuse, not marketplace publication.
