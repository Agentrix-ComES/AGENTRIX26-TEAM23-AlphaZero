"""
Member 4 — Streamlit UI entry point.

Run with:
  streamlit run src/commute_agent/ui/app.py

The app calls run_commute_agent() directly (in-process).
Swap for an httpx call to the FastAPI backend if you prefer a split process.
"""

from __future__ import annotations

import streamlit as st

from commute_agent.core.logging import setup_logging
from commute_agent.graph.builder import run_commute_agent
from commute_agent.ui.components.agent_trace import render_agent_trace
from commute_agent.ui.components.bilingual_response import render_bilingual_response
from commute_agent.ui.components.disruption_banner import render_disruption_banner
from commute_agent.ui.components.route_card import render_route_card

setup_logging()

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Lanka Commute Agent",
    page_icon="🚂",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Sidebar — demo controls ───────────────────────────────────────────────────
with st.sidebar:
    st.title("🚂 Lanka Commute")
    st.caption("AGENTRIX 2026 · Team 23 · AlphaZero")
    st.divider()

    st.subheader("Demo Controls")
    st.caption("Activate a disruption scenario to trigger the replanning flow.")

    # TODO(Member 4 / Member 5): Wire these buttons to the activation API endpoint
    #   POST /api/v1/disruptions/{id}/activate
    #   or call retrieval._load_active_disruptions() override directly.
    if st.button("🔴 Activate: Train 1015 Delay (45 min)", use_container_width=True):
        st.session_state["demo_disruption"] = "D001"
        st.toast("Disruption D001 activated — Train 1015 now delayed 45 min", icon="⚠️")

    if st.button("🔴 Activate: Train 8731 Cancellation", use_container_width=True):
        st.session_state["demo_disruption"] = "D002"
        st.toast("Disruption D002 activated — Train 8731 cancelled", icon="🚨")

    if st.button("✅ Clear all disruptions", use_container_width=True):
        st.session_state.pop("demo_disruption", None)
        from commute_agent.tools.cache import invalidate_all
        invalidate_all()
        st.toast("All disruptions cleared", icon="✅")

    st.divider()
    st.caption("Example queries:")
    st.code("What time is the morning train to Kandy?", language=None)
    st.code("කොළඹ සිට කෑගල්ල ට ට්‍රේන් ?", language=None)
    st.code("கொழும்பிலிருந்து கண்டிக்கு?", language=None)

# ── Main content ──────────────────────────────────────────────────────────────
st.title("🚂 Disruption-Aware Commute Agent")
st.caption("Ask about trains on the Colombo–Kandy or Colombo–Galle lines in English, Sinhala, or Tamil.")

query = st.text_input(
    "Your journey query",
    placeholder="e.g. What time is the morning train from Colombo to Kandy?",
    label_visibility="collapsed",
)

submit = st.button("Find my train →", type="primary", use_container_width=False)

if submit and query.strip():
    with st.spinner("Planning your journey…"):
        try:
            state = run_commute_agent(query.strip())
        except Exception as exc:
            st.error(f"Agent error: {exc}", icon="❌")
            st.stop()

    # ── Detected language chip ────────────────────────────────────────────────
    lang_map = {"si": "🇱🇰 Sinhala", "ta": "🇱🇰 Tamil", "en": "🇬🇧 English"}
    lang_label = lang_map.get(state.get("language", "en"), state.get("language", "en"))
    st.caption(f"Detected language: **{lang_label}**")

    st.divider()

    # ── Disruption banner ─────────────────────────────────────────────────────
    render_disruption_banner(state.get("disruption_status"))

    # ── Route cards ───────────────────────────────────────────────────────────
    disruption = state.get("disruption_status", {})
    has_disruption = disruption and disruption.get("level") != "clear"

    if has_disruption and state.get("alternative_route"):
        col_orig, col_alt = st.columns(2)
        with col_orig:
            render_route_card(state.get("candidate_route"), title="Original Route (Disrupted)")
        with col_alt:
            render_route_card(state.get("alternative_route"), title="✅ Alternative Route")
    else:
        render_route_card(state.get("candidate_route"), title="Your Route")

    # ── All available routes (collapsible) ───────────────────────────────────
    candidate_routes: list[dict] = state.get("candidate_routes", [])
    if len(candidate_routes) > 1:
        with st.expander(f"Show all {len(candidate_routes)} options from Google Maps"):
            for i, r in enumerate(candidate_routes):
                st.markdown(f"**Option {i + 1}** — {r.get('description', r.get('line', r.get('route_id', '—')))}")
                dep = (r.get("departure_times") or ["—"])[0]
                arr = (r.get("arrival_times") or ["—"])[-1]
                st.caption(f"Departs {dep} · Arrives {arr} · {len(r.get('stops', []))} stops")
                st.divider()

    st.divider()

    # ── Bilingual response ────────────────────────────────────────────────────
    render_bilingual_response(
        native_response=state.get("final_response_native", ""),
        english_response=state.get("final_response_en", ""),
        language=state.get("language", "en"),
    )

    st.divider()

    # ── Agent trace panel ────────────────────────────────────────────────────
    render_agent_trace(state.get("trace", []))

    # ── Error display (non-fatal) ────────────────────────────────────────────
    if state.get("error"):
        with st.expander("⚠️ Agent note"):
            st.warning(state["error"])

elif submit:
    st.warning("Please enter a journey query.", icon="⚠️")
