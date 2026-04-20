"""Tab 1 — Pipeline Monitor: table cards, freshness, and signals list."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from agent.lineage import LAYERS
from ui.components import (
    etl_run_history,
    fetch_df,
    format_timestamp,
    health_badge,
    latest_signals,
    recent_revenue_usd,
    severity_badge,
    table_health_for,
    yesterday_revenue_usd,
)


def _table_card(name: str):
    row_count = 0
    try:
        row_count = int(fetch_df(f"SELECT COUNT(*) AS n FROM {name}")["n"].iloc[0])
    except Exception:
        row_count = 0
    last_run_df = fetch_df(
        "SELECT finished_at FROM etl_runs WHERE status='success' ORDER BY run_id DESC LIMIT 1"
    )
    last_run = last_run_df["finished_at"].iloc[0] if not last_run_df.empty else None
    status = table_health_for(name)

    st.markdown(
        f"""
        <div style="border:1px solid #333; border-radius:10px; padding:12px 14px; background:#111;
                    margin-bottom:10px;">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <div style="font-family:ui-monospace,monospace;font-weight:600;font-size:14px;">
              {name}
            </div>
            <div>{health_badge(status)}</div>
          </div>
          <div style="color:#aaa;font-size:12px;margin-top:6px;">
            {row_count:,} rows · last run {format_timestamp(last_run) if last_run else '—'}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _kpi_block():
    revenue_y = yesterday_revenue_usd()
    revenue_7 = recent_revenue_usd(7)
    open_signals = fetch_df(
        "SELECT COUNT(*) AS n FROM signals WHERE investigated = 0"
    )["n"].iloc[0]
    high_signals = fetch_df(
        "SELECT COUNT(*) AS n FROM signals WHERE severity='HIGH' AND investigated = 0"
    )["n"].iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Revenue (yesterday)", f"${revenue_y:,.0f}")
    c2.metric("Revenue (7d)", f"${revenue_7:,.0f}")
    c3.metric("Open signals", int(open_signals or 0))
    c4.metric("HIGH severity", int(high_signals or 0))


def render():
    st.subheader("Pipeline Monitor")
    _kpi_block()

    st.markdown("#### Layers")
    cols = st.columns(3)
    layer_order = [("raw", "Raw"), ("staging", "Staging"), ("mart", "Mart")]
    for col, (layer_key, label) in zip(cols, layer_order):
        with col:
            st.markdown(f"**{label}**")
            for tbl in sorted(LAYERS[layer_key]):
                _table_card(tbl)

    st.markdown("#### Recent signals")
    signals = latest_signals(limit=15)
    if not signals:
        st.info("No signals detected yet. Inject a bug and run the ETL to generate signals.")
        return

    for sig in signals:
        container = st.container()
        with container:
            badge = severity_badge(sig["severity"])
            investigated = "✔ investigated" if sig.get("investigated") else "○ open"
            st.markdown(
                f"<div style='padding:10px;border:1px solid #2a2a2a;border-radius:8px;"
                f"margin-bottom:6px;background:#0b0b0b;'>"
                f"<div style='display:flex;justify-content:space-between;align-items:center;'>"
                f"<div><b>{sig['table_name']}</b> — {sig['metric']} {badge}"
                f" <span style='color:#888;font-size:11px;'>{format_timestamp(sig['detected_at'])}</span></div>"
                f"<div style='color:#888;font-size:11px;'>{investigated}</div>"
                f"</div>"
                f"<div style='color:#ccc;font-size:13px;margin-top:4px;'>{sig['details']}</div>"
                f"<div style='color:#888;font-size:11px;'>observed {sig['observed_value']:.4g} · "
                f"baseline {sig['baseline_value']:.4g}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
            if st.button(
                "Investigate →",
                key=f"investigate_{sig['signal_id']}",
                type="primary",
                use_container_width=False,
            ):
                st.session_state["investigation_signal"] = sig
                st.session_state["active_tab"] = "investigation"
                st.rerun()

    st.markdown("#### ETL Run History")
    history = etl_run_history(limit=10)
    if history.empty:
        st.caption("No ETL runs yet.")
    else:
        st.dataframe(history, use_container_width=True, hide_index=True)
