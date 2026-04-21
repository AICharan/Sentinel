from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import FRONTEND_ORIGIN
from app.db import fetch_one, init_db
from app.routes import admin, ai, banking, pipeline
from app.seed import seed_all
from app.services.pipeline_runner import run_pipeline

app = FastAPI(title="ETL Copilot", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    raw_count = fetch_one("SELECT COUNT(*) AS count FROM raw_transactions") or {"count": 0}
    if not raw_count["count"]:
        seed_all()
        run_pipeline()


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


app.include_router(banking.router)
app.include_router(admin.router)
app.include_router(ai.router)
app.include_router(pipeline.router)
