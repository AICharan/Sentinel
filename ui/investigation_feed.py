"""Tab 2 — Investigation Feed. The money shot: live streaming agent reasoning."""
from __future__ import annotations

import json
import sqlite3
from typing import Iterable

import streamlit as st

from agent.sentinel import AgentEvent, investigate
from config import DB_PATH
from simulator.schema import get_connection
from ui.components import (
    fetch_df,
    format_timestamp,
    investigations_last,
    pretty_json,
)


PROPOSALS_KEY = "pending_proposals"


def _ensure_state():
    st.session_state.setdefault(PROPOSALS_KEY, [])
    st.session_state.setdefault("last_investigation_trace", None)


def _render_event(event: dict, placeholder=None):
    target = placeholder if placeholder is not None else st
    kind = event.get("kind")
    payload = event.get("payload", {})
    if kind == "thinking":
        target.markdown(
            f"<div style='color:#bbb;font-style:italic;padding:8px 10px;"
            f"border-left:3px solid #555;margin-bottom:6px;'>"
            f"{payload.get('text','')}</div>",
            unsafe_allow_html=True,
        )
    elif kind == "tool_call":
        name = payload.get("name", "?")
        inp = payload.get("input", {})
        target.markdown(
            f"<div style='background:#0b1a33;border:1px solid #1f4bdb;border-radius:8px;"
            f"padding:10px 12px;margin-bottom:6px;'>"
            f"<div style='color:#64a7ff;font-weight:600;font-family:ui-monospace,monospace;"
            f"font-size:13px;'>→ tool_use · {name}</div>"
            f"<pre style='color:#cfe3ff;font-size:12px;margin:6px 0 0 0;white-space:pre-wrap;'>"
            f"{pretty_json(inp)}</pre></div>",
            unsafe_allow_html=True,
        )
    elif kind == "tool_result":
        name = payload.get("name", "?")
        result = payload.get("result", {})
        preview = pretty_json(result)
        if len(preview) > 2000:
            preview = preview[:2000] + "\n... (truncated)"
        target.markdown(
            f"<div style='background:#0b2012;border:1px solid #1e7a36;border-radius:8px;"
            f"padding:10px 12px;margin-bottom:6px;'>"
            f"<div style='color:#6bd98a;font-weight:600;font-family:ui-monospace,monospace;"
            f"font-size:13px;'>← tool_result · {name}</div>"
            f"<pre style='color:#d9ffe1;font-size:12px;margin:6px 0 0 0;white-space:pre-wrap;'>"
            f"{preview}</pre></div>",
            unsafe_allow_html=True,
        )
    elif kind == "final_report":
        md = payload.get("markdown", "")
        target.markdown(
            f"<div style='border:2px solid #faad14;border-radius:10px;padding:14px 16px;"
            f"background:#1a1405;margin:10px 0;'>"
            f"<div style='color:#faad14;font-weight:700;margin-bottom:6px;'>"
            f"📋 Final Incident Report</div></div>",
            unsafe_allow_html=True,
        )
        target.markdown(md)
    elif kind == "usage":
        tokens_in = payload.get("input_tokens", 0)
        tokens_out = payload.get("output_tokens", 0)
        cost = payload.get("cost_usd", 0.0)
        target.caption(
            f"tokens · in {tokens_in:,} · out {tokens_out:,} · cost ${cost:.4f}"
        )
    elif kind == "error":
        target.error(payload.get("message", "unknown error"))


def _extract_proposals(events: list[dict]) -> list[dict]:
    out = []
    for i, ev in enumerate(events):
        if ev.get("kind") != "tool_result":
            continue
        payload = ev.get("payload", {})
        name = payload.get("name")
        result = payload.get("result", {})
        if not isinstance(result, dict):
            continue
        if name == "propose_quarantine" and result.get("kind") == "quarantine":
            out.append({"idx": i, **result})
        elif name == "propose_fix" and result.get("kind") == "fix":
            out.append({"idx": i, **result})
    return out


def _apply_quarantine(table_name: str, filter_sql: str, reason: str) -> dict:
    conn = get_connection()
    try:
        conn.execute("BEGIN")
        if table_name == "raw_transactions":
            # Move matching rows to the quarantine table, then delete them.
            conn.execute(
                f"""
                INSERT OR REPLACE INTO raw_transactions_quarantine
                SELECT txn_id, account_id, amount, currency, txn_timestamp,
                       merchant_id, txn_type, raw_payload,
                       datetime('now') AS quarantined_at, ? AS reason
                FROM raw_transactions WHERE {filter_sql}
                """,
                (reason,),
            )
            moved = conn.execute(
                f"SELECT COUNT(*) AS n FROM raw_transactions WHERE {filter_sql}"
            ).fetchone()["n"]
            conn.execute(f"DELETE FROM raw_transactions WHERE {filter_sql}")
            conn.execute("COMMIT")
            return {"quarantined_rows": int(moved)}
        # Generic path: just delete (no quarantine table for other sources in demo).
        cnt = conn.execute(
            f"SELECT COUNT(*) AS n FROM {table_name} WHERE {filter_sql}"
        ).fetchone()["n"]
        conn.execute(f"DELETE FROM {table_name} WHERE {filter_sql}")
        conn.execute("COMMIT")
        return {"deleted_rows": int(cnt)}
    except sqlite3.Error as exc:
        conn.execute("ROLLBACK")
        return {"error": str(exc)}
    finally:
        conn.close()


def _apply_fix(sql_statements: list[str]) -> dict:
    conn = get_connection()
    results = []
    try:
        conn.execute("BEGIN")
        for stmt in sql_statements:
            try:
                cur = conn.execute(stmt)
                results.append({"statement": stmt, "rowcount": cur.rowcount})
            except sqlite3.Error as exc:
                conn.execute("ROLLBACK")
                return {"error": str(exc), "at": stmt}
        conn.execute("COMMIT")
        return {"applied": results}
    finally:
        conn.close()


def _run_pipeline_and_detect() -> None:
    from agent.detector import run_detection
    from simulator.etl import run_pipeline

    run_pipeline()
    run_detection()


def _run_investigation(signal: dict):
    _ensure_state()
    container = st.container()
    header = container.empty()
    trace_container = container.container()
    header.markdown(
        f"**Investigating signal #{signal.get('signal_id')}** · "
        f"{signal.get('table_name')} · {signal.get('metric')}"
    )
    trace: list[dict] = []
    try:
        for event in investigate(signal):
            trace.append(event.as_dict())
            with trace_container:
                _render_event(event.as_dict())
    except Exception as exc:  # noqa: BLE001
        trace_container.error(f"Investigation failed: {exc}")
    st.session_state["last_investigation_trace"] = trace
    st.session_state[PROPOSALS_KEY] = _extract_proposals(trace)


def render():
    _ensure_state()
    st.subheader("Investigation Feed")

    col_a, col_b = st.columns([3, 1])
    with col_a:
        signal = st.session_state.get("investigation_signal")
        if signal:
            st.info(
                f"Selected signal #{signal.get('signal_id')} · {signal.get('table_name')} · "
                f"{signal.get('metric')} · severity {signal.get('severity')}"
            )
    with col_b:
        col_b1, col_b2 = st.columns(2)
        with col_b1:
            if st.button("▶ Run", use_container_width=True, type="primary",
                         disabled=signal is None):
                _run_investigation(signal)
        with col_b2:
            if st.button("↺ Replay", use_container_width=True):
                last = investigations_last()
                if last:
                    st.session_state["last_investigation_trace"] = last.get("trace")

    trace = st.session_state.get("last_investigation_trace")
    if not trace:
        st.caption(
            "Pick a signal from Pipeline Monitor and click ▶ Run to watch Sentinel "
            "investigate. Each tool call and result streams here in real time."
        )
    else:
        st.markdown("---")
        for ev in trace:
            _render_event(ev)

    proposals = st.session_state.get(PROPOSALS_KEY) or []
    if proposals:
        st.markdown("---")
        st.markdown("### 🛠 Proposed actions")
        for i, p in enumerate(proposals):
            kind = p.get("kind")
            with st.container(border=True):
                if kind == "quarantine":
                    st.markdown(
                        f"**Quarantine** · `{p.get('table')}` · "
                        f"est. **{p.get('estimated_rows', 0):,}** rows"
                    )
                    st.code(f"WHERE {p.get('filter_sql')}", language="sql")
                    st.caption(p.get("reason", ""))
                    if st.button("Approve quarantine", key=f"ql_{i}"):
                        res = _apply_quarantine(
                            p["table"], p["filter_sql"], p.get("reason", "")
                        )
                        st.success(f"Applied: {res}")
                        st.session_state[PROPOSALS_KEY] = [
                            x for j, x in enumerate(proposals) if j != i
                        ]
                        _run_pipeline_and_detect()
                        st.rerun()
                elif kind == "fix":
                    st.markdown(f"**Fix** — {p.get('description', '')}")
                    for stmt in p.get("sql_statements", []):
                        st.code(stmt, language="sql")
                    st.caption(p.get("rationale", ""))
                    if st.button("Approve fix", key=f"fx_{i}"):
                        res = _apply_fix(p.get("sql_statements", []))
                        if "error" in res:
                            st.error(res["error"])
                        else:
                            st.success(f"Applied {len(res.get('applied', []))} statement(s).")
                            st.session_state[PROPOSALS_KEY] = [
                                x for j, x in enumerate(proposals) if j != i
                            ]
                            _run_pipeline_and_detect()
                            st.rerun()

        if st.button("✅ Approve All Proposals", type="primary"):
            for p in list(proposals):
                if p.get("kind") == "quarantine":
                    _apply_quarantine(p["table"], p["filter_sql"], p.get("reason", ""))
                elif p.get("kind") == "fix":
                    _apply_fix(p.get("sql_statements", []))
            _run_pipeline_and_detect()
            st.session_state[PROPOSALS_KEY] = []
            st.success("All proposals applied and pipeline rerun.")
            st.rerun()
