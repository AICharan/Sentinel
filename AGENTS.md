# Sentinel Codex Guide

## Project Purpose

Sentinel is a local Streamlit demo for ETL impact analysis and auto-remediation. It seeds synthetic banking data into SQLite, runs a multi-layer ETL pipeline, detects data quality signals, maps lineage, and uses an OpenAI-powered agent with tool calling to investigate incidents and propose fixes.

## Architecture

- `app.py` is the Streamlit entry point and sidebar controller.
- `config.py` owns paths, environment settings, model selection, pricing, and data-size knobs.
- `simulator/` contains SQLite schema creation, seed data, ETL stages, and deterministic bug injections.
- `agent/` contains detection logic, prompts, tool schemas, tool dispatch, and the OpenAI function-calling loop.
- `ui/` contains Streamlit tabs and shared UI helpers.
- `tests/` contains focused smoke coverage for core local behavior.

## Setup

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Configure environment:

```powershell
Copy-Item .env.example .env
```

Then set `OPENAI_API_KEY` in `.env`. Optionally set `SENTINEL_MODEL`; the project default is `gpt-4.1`.

## Run

Start the app locally:

```powershell
python -m streamlit run app.py --server.headless true --server.port 8599 --browser.gatherUsageStats false
```

The first launch may seed data and run ETL, which can take around 20 seconds with the default synthetic dataset size.

## Test

Run the smoke tests:

```powershell
python -m pytest tests
```

## Codex Guardrails

- Keep the app Streamlit-based unless the user explicitly asks for a UI framework change.
- Preserve the synthetic data and ETL flow: seed data, run ETL, detect signals, investigate, propose fixes.
- Avoid editing generated SQLite data or cache artifacts unless the task specifically requires it.
- Prefer focused tests around changed behavior instead of broad unrelated rewrites.
- Keep provider behavior OpenAI-based; this project uses `OPENAI_API_KEY`, `SENTINEL_MODEL`, and the `openai` Python package.
- Keep changes tightly scoped and avoid refactoring demo content or README narrative unless requested.
