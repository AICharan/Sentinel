# Sentinel (Hackathon-Compliant Edition)

Sentinel is an AI-powered ETL incident response system for simulated banking data quality failures.

This version is aligned to the hackathon constraint that **Streamlit apps are banned**.  
The UI is now a **React frontend** backed by a **FastAPI backend**.

## Stack

- Backend: `FastAPI` + existing Sentinel simulation/agent modules
- Frontend: `React` (Vite)
- Database: local SQLite (`data/sentinel.db`)
- AI: OpenAI tool-calling via existing `agent/` logic

## Quick Start

1. Install Python deps:

```bash
pip install -r requirements.txt
```

2. Configure environment:

```bash
cp .env.example .env
# then set OPENAI_API_KEY=...
```

3. Run backend API:

```bash
uvicorn run_api:app --reload --host 127.0.0.1 --port 8000
```

4. Run frontend:

```bash
cd frontend
npm install
npm run dev
```

5. Open app:

- Frontend: `http://127.0.0.1:5173`
- API: `http://127.0.0.1:8000/api/health`

## Features Preserved

- Pipeline monitor with KPI tiles and table health
- Bug injection and reset workflows
- Investigation feed with model tool-call trace
- Proposal approval (quarantine/fix)
- Lineage and blast radius display
- Chat with Sentinel agent

## Policy Notes

- Legacy Streamlit files (`app.py`, `ui/*`) are retained only as reference.
- The supported runtime path for hackathon submission is:
  - `run_api.py` + `backend/api.py`
  - `frontend/` React app

