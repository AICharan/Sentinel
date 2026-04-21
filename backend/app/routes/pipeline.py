from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import text

from app.db import db_connect
from app.services.codex_trace import trace_event
from app.services.fix_applier import apply_file_edits
from app.services.pipeline_runner import run_pipeline
from app.services.snapshot import create_snapshot, restore_snapshot
from app.services.state_store import get_state, update_state
from app.services.test_runner import run_pytest

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


class ApplyFixRequest(BaseModel):
    change: dict
    fix: dict


class RollbackRequest(BaseModel):
    snapshot_id: str


@router.post("/run")
def pipeline_run() -> dict:
    try:
        result = run_pipeline()
        update_state(pipeline_status={"healthy": True, "last_run_at": result["last_run_at"], "message": "Pipeline healthy"})
        return {"result": result, "trace": [trace_event("run_pipeline", "Ran ETL pipeline", "Pipeline completed successfully")]}
    except Exception as exc:  # noqa: BLE001
        update_state(pipeline_status={"healthy": False, "last_run_at": None, "message": str(exc)})
        return {"result": None, "error": str(exc), "trace": [trace_event("run_pipeline", "Pipeline failed", str(exc), status="failed")]}


@router.post("/test")
def pipeline_test() -> dict:
    result = run_pytest()
    update_state(latest_test_result=result)
    return {"result": result, "trace": [trace_event("run_tests", "Executed pytest", result["summary"], status="completed" if result["ok"] else "failed")]}


@router.post("/apply-fix")
def apply_fix(request: ApplyFixRequest) -> dict:
    snapshot = create_snapshot(request.change)
    trace = [
        trace_event("snapshot_files", "Snapshot created", f"Saved ETL files to snapshot {snapshot['id']}"),
        trace_event("apply_patch", "Applied selected fix", request.fix["title"]),
    ]
    apply_file_edits(request.fix["file_edits"])
    test_result = run_pytest()
    if not test_result["ok"]:
        restore_snapshot(snapshot["id"])
        trace.append(trace_event("rollback_failed_fix", "Rolled back failed fix", "Tests failed after applying fix", status="failed"))
        update_state(latest_test_result=test_result)
        return {"ok": False, "snapshot": snapshot, "tests": test_result, "trace": trace}
    result = run_pipeline()
    trace.append(trace_event("promote_fix", "Promoted fix", "Pipeline and tests are healthy"))
    update_state(
        latest_test_result=test_result,
        pipeline_status={"healthy": True, "last_run_at": result["last_run_at"], "message": "Fix applied and promoted"},
    )
    with db_connect() as connection:
        connection.execute(
            text("INSERT INTO agent_runs (id, timestamp, change_json, trace_json, status) VALUES (:id, :timestamp, :change_json, :trace_json, :status)"),
            {
                "id": f"run_{datetime.now(timezone.utc).timestamp()}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "change_json": json.dumps(request.change),
                "trace_json": json.dumps(trace),
                "status": "fix_applied",
            },
        )
    return {"ok": True, "snapshot": snapshot, "tests": test_result, "pipeline": result, "trace": trace}


@router.post("/rollback")
def rollback(request: RollbackRequest) -> dict:
    snapshot = restore_snapshot(request.snapshot_id)
    test_result = run_pytest()
    update_state(latest_test_result=test_result, pipeline_status={"healthy": False, "last_run_at": None, "message": "Rolled back snapshot"})
    return {
        "snapshot": snapshot,
        "tests": test_result,
        "trace": [trace_event("rollback_snapshot", "Restored snapshot", f"Rolled back to {request.snapshot_id}")],
    }
