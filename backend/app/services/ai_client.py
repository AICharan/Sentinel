from __future__ import annotations

import json
from app.config import AI_PROVIDER, AI_TIMEOUT_SECONDS, ETL_DIR, OPENAI_API_KEY, OPENAI_MODEL
from app.services.blast_radius import analyze_change
from app.services.codex_trace import trace_event


SCENARIOS = {
    "column rename: raw_transactions.amount -> amt": {
        "change_type": "column_rename",
        "table": "raw_transactions",
        "old_name": "amount",
        "new_name": "amt",
        "confidence": 0.95,
    },
    "taxonomy change: category food splits into groceries and restaurants": {
        "change_type": "enum_value_change",
        "table": "raw_transactions",
        "old_name": "Food",
        "new_name": "Groceries,Restaurants",
        "confidence": 0.88,
    },
    "type change: txn_date from text to timestamp": {
        "change_type": "column_type_change",
        "table": "raw_transactions",
        "old_name": "txn_date",
        "new_name": "txn_date",
        "old_type": "TEXT",
        "new_type": "TIMESTAMP",
        "confidence": 0.9,
    },
    "fx column rename: fx_rates.rate_to_usd -> usd_rate": {
        "change_type": "column_rename",
        "table": "fx_rates",
        "old_name": "rate_to_usd",
        "new_name": "usd_rate",
        "confidence": 0.94,
    },
    "new required column: raw_transactions gains txn_channel with not null": {
        "change_type": "column_added",
        "table": "raw_transactions",
        "old_name": None,
        "new_name": "txn_channel",
        "new_type": "TEXT NOT NULL",
        "confidence": 0.82,
    },
}


class AIClient:
    def generate(self, prompt: str, system: str, json_schema: dict | None = None, json_mode: bool = True) -> dict:
        if AI_PROVIDER == "mock":
            return mock_generate(prompt)
        return openai_generate(prompt, system, json_schema, json_mode)


def mock_generate(prompt: str) -> dict:
    lower = prompt.lower()
    for key, value in SCENARIOS.items():
        if key in lower or value.get("old_name", "") and str(value.get("old_name")).lower() in lower:
            return dict(value)
    if "renamed amount to amt" in lower:
        return dict(SCENARIOS["column rename: raw_transactions.amount -> amt"])
    return {
        "change_type": "column_rename",
        "table": "raw_transactions",
        "old_name": "amount",
        "new_name": "amt",
        "confidence": 0.8,
    }


def _file_contents(paths: list[str]) -> dict[str, str]:
    return {path: (ETL_DIR.parent / path).read_text(encoding="utf-8") for path in paths}


def mock_parse_change(description: str) -> dict:
    payload = dict(mock_generate(description))
    payload["trace"] = [trace_event("parse_change", "Parsed natural-language change", description)]
    return payload


def mock_analyze(change: dict) -> dict:
    result = analyze_change(change)
    result["trace"] = [
        trace_event("inspect_dag", "Inspected pipeline DAG", f"Found {len(result['affected_nodes'])} downstream nodes"),
        trace_event("search_files", "Searched downstream files", f"Matched {len(result['affected_files'])} ETL files"),
        trace_event("estimate_impact", "Estimated business impact", f"{result['estimated_rows_impacted']} rows are in scope"),
    ]
    return result


def _replace_terms(content: str, old: str | None, new: str | None) -> str:
    if old and new:
        return content.replace(old, new)
    return content


def _alias_after(before: str, old: str | None, new: str | None) -> str:
    if not old or not new:
        return before
    target = f'row["{old}"]'
    replacement = f'row.get("{old}", row["{new}"])'
    return before.replace(target, replacement)


def mock_generate_fixes(change: dict, impact: dict) -> dict:
    files = impact["affected_files"] or ["etl/01_clean_transactions.py"]
    contents = _file_contents(files)
    propagate = []
    alias = []
    enforce = []
    for path, before in contents.items():
        propagate.append({"path": path, "before": before, "after": _replace_terms(before, change.get("old_name"), change.get("new_name"))})
        alias_content = _alias_after(before, change.get("old_name"), change.get("new_name"))
        alias.append({"path": path, "before": before, "after": alias_content})
        enforce_content = before
        if "SELECT * FROM raw_transactions" in before and change.get("old_name"):
            insert = f'    if "{change["old_name"]}" not in items[0]:\n        raise KeyError("Expected upstream schema contract to include {change["old_name"]}")\n'
            enforce_content = before.replace("    connection.execute(text(\"DELETE FROM cleaned_transactions\"))\n", insert + "    connection.execute(text(\"DELETE FROM cleaned_transactions\"))\n")
        enforce.append({"path": path, "before": before, "after": enforce_content})
    fixes = [
        {
            "id": "fix_propagate",
            "title": "Propagate rename downstream",
            "description": "Update ETL column references to the new upstream schema.",
            "confidence": 0.91,
            "estimated_risk": "low",
            "strategy": "PROPAGATE",
            "file_edits": propagate,
        },
        {
            "id": "fix_alias",
            "title": "Add compatibility alias at the boundary",
            "description": "Keep old references alive temporarily while upstream stabilizes.",
            "confidence": 0.79,
            "estimated_risk": "medium",
            "strategy": "ALIAS",
            "file_edits": alias,
        },
        {
            "id": "fix_enforce",
            "title": "Enforce schema contract and fail fast",
            "description": "Reject the upstream change until a coordinated release is ready.",
            "confidence": 0.74,
            "estimated_risk": "medium",
            "strategy": "ENFORCE",
            "file_edits": enforce,
        },
    ]
    return {
        "fixes": fixes,
        "trace": [
            trace_event("generate_strategies", "Generated repair strategies", "Created PROPAGATE, ALIAS, and ENFORCE options"),
            trace_event("render_diffs", "Prepared exact diffs", f"Prepared edits across {len(files)} files"),
        ],
    }


def openai_generate(prompt: str, system: str, json_schema: dict | None, json_mode: bool) -> dict:
    from openai import OpenAI

    client = OpenAI(api_key=OPENAI_API_KEY, timeout=AI_TIMEOUT_SECONDS)
    response = client.responses.create(
        model=OPENAI_MODEL,
        input=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
    )
    text = response.output_text
    return json.loads(text)
