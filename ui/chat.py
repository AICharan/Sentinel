"""Tab 4 — Chat with Sentinel."""
from __future__ import annotations

import streamlit as st

from agent.sentinel import chat_once


EXAMPLE_PROMPTS = [
    "What happened to yesterday's revenue?",
    "Why is fact_transactions showing duplicates?",
    "Show me the blast radius of the current incident.",
    "Summarize open signals and recommend next actions.",
]


def _ensure_state():
    st.session_state.setdefault("chat_messages", [])  # OpenAI tool-call message history
    st.session_state.setdefault("chat_display", [])   # shown history (role, content)
    st.session_state.setdefault("chat_cost", 0.0)


def _send(user_text: str):
    st.session_state["chat_display"].append({"role": "user", "content": user_text})
    st.session_state["chat_messages"].append({"role": "user", "content": user_text})
    with st.spinner("Sentinel is thinking…"):
        result = chat_once(st.session_state["chat_messages"])
    st.session_state["chat_messages"] = result["messages"]
    st.session_state["chat_cost"] += result.get("cost_usd", 0.0)

    final = result["final_text"] or "(no response)"
    events = result["events"]
    st.session_state["chat_display"].append(
        {"role": "assistant", "content": final, "events": events}
    )


def render():
    _ensure_state()
    st.subheader("Chat with Sentinel")
    st.caption(
        "Sentinel has access to the same tools as the investigation agent and will "
        "call them as needed."
    )

    chip_cols = st.columns(len(EXAMPLE_PROMPTS))
    for i, prompt in enumerate(EXAMPLE_PROMPTS):
        with chip_cols[i]:
            if st.button(prompt, key=f"chat_chip_{i}", use_container_width=True):
                _send(prompt)
                st.rerun()

    for msg in st.session_state["chat_display"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("events"):
                with st.expander("Tool trace"):
                    for ev in msg["events"]:
                        kind = ev.get("kind")
                        payload = ev.get("payload", {})
                        if kind == "tool_call":
                            st.markdown(
                                f"**→ {payload.get('name')}**"
                            )
                            st.json(payload.get("input", {}))
                        elif kind == "tool_result":
                            st.markdown(f"**← {payload.get('name')}**")
                            st.json(payload.get("result", {}))

    user_input = st.chat_input("Ask Sentinel about the pipeline…")
    if user_input:
        _send(user_input)
        st.rerun()

    if st.session_state["chat_cost"]:
        st.caption(f"session cost · ${st.session_state['chat_cost']:.4f}")
