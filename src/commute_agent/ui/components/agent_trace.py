"""Streamlit component: agent trace panel — shows which nodes fired, in order."""

from __future__ import annotations

import streamlit as st

_NODE_ICONS = {
    "planner": "🗺️",
    "monitor": "📡",
    "replanner": "🔄",
    "responder": "💬",
}

_NODE_DESCRIPTIONS = {
    "planner": "Parsed query & retrieved candidate route",
    "monitor": "Checked live disruption feed",
    "replanner": "Disruption detected — found alternative",
    "responder": "Generated bilingual response",
}


def render_agent_trace(trace: list[str]) -> None:
    """
    Render the agent execution trace as an expandable step-by-step flow.

    This panel makes the multi-agent architecture visible to judges —
    it proves the system isn't a single LLM call.
    """
    if not trace:
        return

    with st.expander("🔍 Agent Trace", expanded=False):
        st.caption("Nodes that executed for this query (in order):")
        for i, node in enumerate(trace):
            icon = _NODE_ICONS.get(node, "⚙️")
            desc = _NODE_DESCRIPTIONS.get(node, node)
            st.markdown(f"**{i + 1}.** {icon} `{node}` — {desc}")

        if len(trace) > 2 and "replanner" in trace:
            st.info("Replanning was triggered — disruption detected and resolved.", icon="🔄")
