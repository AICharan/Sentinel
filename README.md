# ETL Copilot

ETL Copilot is a customer-facing hackathon prototype that shows how Codex can help ETL teams detect upstream schema changes, estimate downstream blast radius, generate repair strategies, apply patches, run tests, and roll back safely.

The demo has two live surfaces:

- Customer dashboards at `/user/1` and `/user/2`
- An enterprise-style admin console at `/admin`

The admin experience shows a full Codex remediation loop:

1. Parse a natural-language change
2. Inspect the pipeline DAG
3. Estimate blast radius
4. Generate three fix strategies
5. Show exact diffs
6. Snapshot ETL files
7. Apply a selected patch
8. Run tests
9. Roll back if needed

## Stack

- Backend: FastAPI, SQLAlchemy Core, SQLite, pytest
- Frontend: React 18, Vite, TypeScript, TailwindCSS, React Flow, Recharts
- AI: provider-agnostic `AIClient` with deterministic `mock` mode by default
- Adoption package: Codex skill, MCP server, plugin scaffold, GitHub Actions example

## Quick Start

1. Copy environment defaults:

```powershell
Copy-Item .env.example .env
```

2. Install dependencies:

```powershell
make install
```

3. Seed demo data and run the ETL:

```powershell
make seed
make pipeline
```

4. Run tests:

```powershell
make test
```

5. Start the demo:

```powershell
make dev
```

Frontend: `http://localhost:5173`

Key routes:

- `http://localhost:5173/user/1`
- `http://localhost:5173/user/2`
- `http://localhost:5173/admin`

## Demo Story

The primary scenario is `raw_transactions.amount -> raw_transactions.amt`.

- The admin loads the scenario or types it in natural language
- The backend mutates the source schema transactionally
- The ETL breaks because downstream files still reference `row["amount"]`
- ETL Copilot analyzes the graph, shows impact, and produces three repair options
- The chosen fix snapshots files, applies changes, runs pytest, and returns the graph to healthy

## Codex Integration

Codex is represented in four ways:

- Build-time: repo guardrails in `AGENTS.md`
- Runtime: visible `Codex Trace` events in the admin console
- Reuse: `.agents/skills/etl-remediation/SKILL.md`, `mcp/`, and `plugins/etl-copilot/`
- Delivery: `.github/workflows/codex-demo-readiness.yml`

## Commands

- `make install` installs backend and frontend dependencies
- `make seed` resets the database and seeds deterministic demo data
- `make pipeline` runs the ETL pipeline
- `make test` runs backend pytest
- `make dev` starts backend and frontend dev servers
- `make demo` seeds, runs pipeline, and starts both servers
- `make reset` drops the database and snapshots before reseeding
- `make mcp` starts the MCP server

## Notes

- `AI_PROVIDER=mock` is the default and supports all demo scenarios without API keys.
- `AI_PROVIDER=openai` is available behind the same interface for live mode.
- The frontend polls user dashboards every 5 seconds so repaired data appears live during the demo.
