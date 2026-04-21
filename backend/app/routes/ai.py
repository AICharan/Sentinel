from __future__ import annotations

import json

from fastapi import APIRouter
from pydantic import BaseModel

from app.db import fetch_all
from app.services.ai_client import AIClient, mock_analyze, mock_generate_fixes, mock_parse_change
from app.services.blast_radius import analyze_change
from app.services.state_store import update_state

router = APIRouter(prefix="/api/ai", tags=["ai"])
client = AIClient()


class ParseRequest(BaseModel):
    description: str


class AnalyzeRequest(BaseModel):
    change: dict


class GenerateRequest(BaseModel):
    change: dict
    impact: dict


def _schema_snapshot() -> dict:
    tables = ["raw_transactions", "fx_rates", "cleaned_transactions", "enriched_transactions"]
    return {table: fetch_all(f"PRAGMA table_info({table})") for table in tables}


def analyze_change_payload(change: dict) -> dict:
    result = mock_analyze(change)
    update_state(last_analysis=result)
    return result


@router.post("/parse-nl-change")
def parse_nl_change(request: ParseRequest) -> dict:
    parsed = mock_parse_change(request.description)
    return parsed


@router.post("/analyze")
def analyze(request: AnalyzeRequest) -> dict:
    return analyze_change_payload(request.change)


@router.post("/generate-fixes")
def generate_fixes(request: GenerateRequest) -> dict:
    result = mock_generate_fixes(request.change, request.impact)
    update_state(last_fixes=result)
    return result
