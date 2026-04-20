"""Sentinel — AI agent for ETL data-quality monitoring. Streamlit entry point."""
from __future__ import annotations

import sys
from pathlib import Path

# Make sure the package root is importable when running `streamlit run app.py`.
ROOT = Path(__file__).parent.resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from agent.detector import run_detection
from config import DB_PATH
from simulator.bugs import BUG_CATALOG, BUG_DESCRIPTIONS, reset_bugs
from simulator.etl import run_pipeline
from simulator.schema import create_all
from simulator.seed import seed_all
from ui import chat as chat_tab
from ui import investigation_feed as inv_tab
from ui import lineage_view as lineage_tab
from ui import pipeline_monitor as monitor_tab
from ui.components import (
    active_bugs,
    etl_run_history,
    fetch_df,
    yesterday_revenue_usd,
)


st.set_page_config(
    page_title="Sentinel · ETL DQ Agent",
    page_icon="🛡",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------------------------
# bootstrap: create schema + seed on first run
# ---------------------------------------------------------------------------


def _bootstrap():
    create_all()
    raw = fetch_df("SELECT COUNT(*) AS n FROM raw_transactions")
    n = int(raw["n"].iloc[0] or 0)
    if n == 0:
        with st.spinner("Seeding synthetic banking data (one-time, ~20s)…"):
            seed_all()
        with st.spinner("Running initial ETL pipeline…"):
            run_pipeline()
            run_detection()


if "bootstrapped" not in st.session_state:
    _bootstrap()
    st.session_state["bootstrapped"] = True


# ---------------------------------------------------------------------------
# sidebar
# ---------------------------------------------------------------------------


def _cfo_badge():
    revenue = yesterday_revenue_usd()
    # Expected baseline (rough, pre-bug). Above 10x is almost certainly an incident.
    expected = 4_000_000
    is_anomaly = revenue > expected * 5 or (revenue > 0 and revenue < expected * 0.2)
    color = "#ff4d4f" if is_anomaly else "#52c41a"
    label = "🚨 ANOMALY" if is_anomaly else "✅ NORMAL"
    st.markdown(
        f"""
        <div style="border:2px solid {color};border-radius:12px;padding:14px;
                    background:#0b0b0b;margin-bottom:12px;">
          <div style="color:#aaa;font-size:11px;text-transform:uppercase;letter-spacing:1px;">
            CFO Dashboard · yesterday
          </div>
          <div style="font-size:28px;font-weight:700;color:{color};margin-top:4px;">
            ${revenue:,.0f}
          </div>
          <div style="color:{color};font-weight:600;font-size:12px;">{label}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _inject_bug(name: str):
    func = BUG_CATALOG[name]
    func()
    run_pipeline()
    run_detection()


def _token_cost_meter():
    df = fetch_df(
        "SELECT SUM(input_tokens) AS ti, SUM(output_tokens) AS to_ FROM investigation_log"
    )
    if df.empty:
        return
    ti = int(df["ti"].iloc[0] or 0)
    to_ = int(df["to_"].iloc[0] or 0)
    from config import PRICE_INPUT_PER_1K, PRICE_OUTPUT_PER_1K
    cost = ti / 1000 * PRICE_INPUT_PER_1K + to_ / 1000 * PRICE_OUTPUT_PER_1K
    # Value proposition: each HIGH signal = ~$10k incident (fake but illustrative)
    high_count = fetch_df(
        "SELECT COUNT(*) AS n FROM signals WHERE severity='HIGH'"
    )["n"].iloc[0]
    saved = int(high_count or 0) * 10_000
    st.markdown(
        f"""
        <div style="border:1px solid #333;border-radius:10px;padding:10px 12px;
                    background:#0b0b0b;margin-top:8px;">
          <div style="color:#52c41a;font-size:14px;font-weight:700;">
            ${saved:,} prevented
          </div>
          <div style="color:#aaa;font-size:11px;">
            spent ${cost:.4f} on {ti + to_:,} tokens
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def sidebar():
    with st.sidebar:
        st.markdown("## 🛡 Sentinel")
        st.caption("AI agent for ETL data-quality incident response")

        _cfo_badge()

        st.markdown("### 🐛 Bug injection")
        for name, desc in BUG_DESCRIPTIONS.items():
            if st.button(f"Inject · {name.replace('_',' ').title()}", key=f"bug_{name}",
                         help=desc, use_container_width=True):
                with st.spinner(f"Injecting {name} and running ETL…"):
                    _inject_bug(name)
                st.toast(f"Injected {name}", icon="🐛")
                st.rerun()

        col1, col2 = st.columns(2)
        with col1:
            if st.button("↻ Reset bugs", use_container_width=True):
                with st.spinner("Resetting to clean state…"):
                    reset_bugs()
                    run_pipeline()
                    run_detection()
                st.toast("All bugs reset", icon="✅")
                st.rerun()
        with col2:
            if st.button("▶ Run ETL", type="primary", use_container_width=True):
                with st.spinner("Running ETL pipeline…"):
                    run_pipeline()
                    run_detection()
                st.toast("ETL complete", icon="✅")
                st.rerun()

        bugs = active_bugs()
        if bugs:
            st.markdown("**Active bugs**")
            for b in bugs:
                st.markdown(
                    f"<div style='background:#2a0b0b;border:1px solid #ff4d4f;"
                    f"padding:6px 8px;border-radius:6px;margin-bottom:4px;font-size:11px;'>"
                    f"🐛 <b>{b['bug_name']}</b><br>{b['description']}</div>",
                    unsafe_allow_html=True,
                )
        else:
            st.success("No active bugs", icon="✅")

        with st.expander("ETL Run History", expanded=False):
            df = etl_run_history(limit=10)
            if df.empty:
                st.caption("No runs yet.")
            else:
                st.dataframe(df, use_container_width=True, hide_index=True)

        _token_cost_meter()


# ---------------------------------------------------------------------------
# tabs
# ---------------------------------------------------------------------------


def main():
    sidebar()
    st.title("Sentinel")
    st.caption(
        "An AI data engineer that watches your ETL, investigates anomalies, and "
        "proposes fixes."
    )

    active = st.session_state.get("active_tab", "monitor")
    tab_labels = {
        "monitor": "🩺 Pipeline Monitor",
        "investigation": "🔎 Investigation Feed",
        "lineage": "🕸 Lineage & Blast Radius",
        "chat": "💬 Chat with Sentinel",
    }
    labels = list(tab_labels.values())
    keys = list(tab_labels.keys())
    default_idx = keys.index(active) if active in keys else 0

    # Streamlit tabs don't support programmatic activation well; use radio for control.
    choice = st.radio(
        "View",
        labels,
        index=default_idx,
        horizontal=True,
        label_visibility="collapsed",
    )
    new_key = keys[labels.index(choice)]
    st.session_state["active_tab"] = new_key

    st.markdown("---")
    if new_key == "monitor":
        monitor_tab.render()
    elif new_key == "investigation":
        inv_tab.render()
    elif new_key == "lineage":
        lineage_tab.render()
    elif new_key == "chat":
        chat_tab.render()


if __name__ == "__main__":
    main()
