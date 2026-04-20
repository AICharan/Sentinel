"""Tab 3 — Lineage DAG with blast-radius highlighting and transformation logic panel."""
from __future__ import annotations

from typing import List

import streamlit as st

from agent.lineage import (
    EDGE_TRANSFORMATIONS,
    LAYERS,
    LINEAGE,
    TRANSFORMATION_LOGIC,
    all_nodes,
    blast_radius,
    node_layer,
    upstream,
)
from ui.components import fetch_df, table_health_for


def _node_color(name: str, highlight: set[str], source: str | None) -> str:
    if name == source:
        return "#ff4d4f"
    if name in highlight:
        return "#faad14"
    layer = node_layer(name)
    if layer == "consumer":
        return "#1677ff"
    status = table_health_for(name)
    return {"green": "#52c41a", "yellow": "#faad14", "red": "#ff4d4f"}.get(status, "#555")


def _build_graph(highlight_source: str | None):
    try:
        from streamlit_agraph import Node, Edge, Config, agraph
    except ImportError:
        return None

    highlight = set(blast_radius(highlight_source)) if highlight_source else set()
    nodes: List = []
    edges: List = []

    for name in all_nodes():
        color = _node_color(name, highlight, highlight_source)
        layer = node_layer(name)
        shape = "box" if layer == "consumer" else "dot"
        size = 36 if name == highlight_source else (28 if name in highlight else 20)
        label = name.replace("_", " ")
        nodes.append(Node(id=name, label=label, color=color, shape=shape, size=size))

    for src, targets in LINEAGE.items():
        for tgt in targets:
            is_hot = src == highlight_source or src in highlight
            edge_color = "#ff4d4f" if is_hot else "#555"
            edge_label = EDGE_TRANSFORMATIONS.get((src, tgt), "")
            # Keep edge labels short for readability on the graph
            short_label = edge_label[:40] + "…" if len(edge_label) > 40 else edge_label
            edges.append(
                Edge(source=src, target=tgt, color=edge_color, label=short_label)
            )

    config = Config(
        width=900,
        height=580,
        directed=True,
        physics=True,
        hierarchical=False,
        nodeHighlightBehavior=True,
        highlightColor="#faad14",
        collapsible=False,
    )
    return agraph(nodes=nodes, edges=edges, config=config)


def _render_transformation_panel(table: str) -> None:
    logic = TRANSFORMATION_LOGIC.get(table)
    if not logic:
        st.info(f"No transformation metadata for **{table}** (consumer node).")
        return

    st.markdown(f"### `{table}`")
    st.caption(f"**Layer:** {logic.get('layer', '—').upper()}")
    st.markdown(logic.get("description", ""))

    sensitivity = logic.get("sensitivity")
    if sensitivity:
        color = "#ff4d4f" if "Critical" in sensitivity else ("#faad14" if "High" in sensitivity else "#52c41a")
        st.markdown(
            f"<div style='background:#1a0a0a;border-left:4px solid {color};"
            f"padding:8px 12px;border-radius:4px;font-size:13px;margin:8px 0;'>"
            f"⚠ <b>Sensitivity:</b> {sensitivity}</div>",
            unsafe_allow_html=True,
        )

    key_cols = logic.get("key_columns", [])
    if key_cols:
        st.markdown(f"**Key columns:** `{'`, `'.join(key_cols)}`")

    transforms = logic.get("transformations", [])
    if transforms:
        st.markdown("**Transformation steps:**")
        for t in transforms:
            kind = t.get("kind", "")
            detail = t.get("detail", "")
            sql = t.get("sql", "")
            risk = t.get("risk", "")
            with st.container(border=True):
                st.markdown(
                    f"<span style='background:#003a8c;color:#91d5ff;padding:2px 8px;"
                    f"border-radius:4px;font-size:11px;font-weight:700;'>{kind}</span> "
                    f"&nbsp;{detail}",
                    unsafe_allow_html=True,
                )
                if sql:
                    st.code(sql, language="sql")
                if risk:
                    st.markdown(
                        f"<div style='color:#ff7875;font-size:12px;'>🔴 Risk: {risk}</div>",
                        unsafe_allow_html=True,
                    )

    # Incoming edge transformations
    ups = [n for n in LINEAGE if table in LINEAGE.get(n, [])]
    if ups:
        st.markdown("**Incoming data flows:**")
        for src in ups:
            edge_label = EDGE_TRANSFORMATIONS.get((src, table), "data flow")
            st.markdown(
                f"<div style='font-size:12px;padding:4px 0;'>"
                f"<code>{src}</code> → "
                f"<span style='color:#aaa;font-style:italic;'>{edge_label}</span>"
                f"</div>",
                unsafe_allow_html=True,
            )


def _render_transformation_full_table() -> None:
    """Compact table of all transformation steps across the pipeline."""
    st.markdown("### All transformation steps")
    rows = []
    for tbl, logic in TRANSFORMATION_LOGIC.items():
        for t in logic.get("transformations", []):
            rows.append({
                "Table": tbl,
                "Layer": logic.get("layer", "").upper(),
                "Step": t.get("kind", ""),
                "Detail": t.get("detail", ""),
                "Risk": t.get("risk", ""),
            })
    if rows:
        import pandas as pd
        df = pd.DataFrame(rows)
        st.dataframe(df, use_container_width=True, hide_index=True)


def render():
    st.subheader("Lineage & Blast Radius")

    tab_graph, tab_logic = st.tabs(["DAG View", "Transformation Logic"])

    with tab_graph:
        signals = fetch_df(
            """
            SELECT signal_id, table_name, severity, detected_at, metric
            FROM signals
            WHERE investigated = 0
            ORDER BY
              CASE severity WHEN 'HIGH' THEN 0 WHEN 'MEDIUM' THEN 1 ELSE 2 END,
              detected_at DESC
            LIMIT 10
            """
        )
        options = ["<none>"] + [
            f"{r.table_name} · {r.severity} (#{r.signal_id})" for r in signals.itertuples()
        ]
        pick = st.selectbox("Highlight blast radius from signal:", options, index=0)
        source = None
        if pick != "<none>":
            idx = options.index(pick) - 1
            source = signals.iloc[idx]["table_name"]

        col_graph, col_side = st.columns([3, 1])
        with col_graph:
            res = _build_graph(source)
            if res is None:
                st.warning(
                    "streamlit-agraph not installed. "
                    "Run `pip install streamlit-agraph` and restart."
                )
                st.json(LINEAGE)

        with col_side:
            st.markdown("**Legend**")
            st.markdown(
                "<ul style='padding-left:16px;font-size:13px;'>"
                "<li><span style='color:#ff4d4f;'>●</span> incident source</li>"
                "<li><span style='color:#faad14;'>●</span> in blast radius</li>"
                "<li><span style='color:#52c41a;'>●</span> healthy</li>"
                "<li><span style='color:#1677ff;'>■</span> consumer</li>"
                "</ul>",
                unsafe_allow_html=True,
            )
            if source:
                aff = blast_radius(source)
                consumers = [n for n in aff if node_layer(n) == "consumer"]
                st.markdown("**Affected downstream**")
                for a in aff:
                    icon = "🎯" if node_layer(a) == "consumer" else "⚠"
                    st.markdown(f"- {icon} `{a}`")
                if consumers:
                    st.markdown("**Consumers at risk**")
                    for c in consumers:
                        st.error(c)

        # Node detail panel
        all_table_nodes = [n for n in all_nodes() if node_layer(n) != "consumer" or True]
        selected = st.selectbox(
            "Inspect node transformation logic:",
            ["<select a node>"] + sorted(all_nodes()),
            index=0,
        )
        if selected != "<select a node>":
            st.markdown("---")
            _render_transformation_panel(selected)

    with tab_logic:
        st.markdown(
            "Each row describes one transformation step in the ETL pipeline — "
            "what the step does, and what breaks if it goes wrong."
        )
        _render_transformation_full_table()

        st.markdown("### Edge transformation map")
        st.caption("Every data-flow hop and the key operation applied.")
        import pandas as pd
        edge_rows = [
            {"From": src, "To": tgt, "Transformation": label}
            for (src, tgt), label in EDGE_TRANSFORMATIONS.items()
        ]
        st.dataframe(pd.DataFrame(edge_rows), use_container_width=True, hide_index=True)
