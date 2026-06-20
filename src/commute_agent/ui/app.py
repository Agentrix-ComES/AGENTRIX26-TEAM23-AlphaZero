"""
Streamlit conversational chat UI for the Lanka Commute Agent.

Maintains short-term memory in st.session_state:
  messages          — full chat history for display
  current_intent    — accumulated journey intent across turns
  last_planned_intent — intent used in the most recent graph run (for change detection)

Run with:
  streamlit run src/commute_agent/ui/app.py
"""

from __future__ import annotations

import streamlit as st

from commute_agent.core.exceptions import NLUParseError, OffTopicQueryError
from commute_agent.core.logging import setup_logging
from commute_agent.graph.builder import run_commute_agent_from_intent
from commute_agent.nlu.parser import parse_query, parse_update
from commute_agent.ui.components.agent_trace import render_agent_trace
from commute_agent.ui.components.disruption_banner import render_disruption_banner
from commute_agent.ui.components.route_card import render_route_card

setup_logging()

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Lanka Commute Agent",
    page_icon="🚂",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Session state initialisation ───────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []
if "current_intent" not in st.session_state:
    st.session_state.current_intent = {}
if "last_planned_intent" not in st.session_state:
    st.session_state.last_planned_intent = None

# ── Multilingual clarifying question templates ─────────────────────────────────
_ASK_BOTH = {
    "en": "Sure! Where would you like to travel? Tell me your **departure station** and **destination**. 🚉",
    "si": "ඔබ ගමන් යන ආරම්භ ස්ථානය සහ ගමනාන්තය කරුණාකර සඳහන් කරන්න. 🚉",
    "ta": "நீங்கள் எங்கிருந்து எங்கே பயணிக்க விரும்புகிறீர்கள் என்று சொல்லுங்கள். 🚉",
}
_ASK_ORIGIN = {
    "en": "Got it — heading to **{destination}**. Where will you be **departing from**?",
    "si": "**{destination}** ගමනාන්තය හොඳයි. ඔබ ගමන් ආරම්භ කරන **ස්ථානය** කුමක්ද?",
    "ta": "**{destination}** க்கு செல்கிறீர்கள். நீங்கள் **எங்கிருந்து** புறப்படுவீர்கள்?",
}
_ASK_DESTINATION = {
    "en": "Departing from **{origin}**. Where would you like to **go**?",
    "si": "**{origin}** සිට ගමන් ආරම්භ. ඔබ **ගමන් යන ස්ථානය** කුමක්ද?",
    "ta": "**{origin}** இலிருந்து புறப்படுகிறீர்கள். நீங்கள் **எங்கே போக** விரும்புகிறீர்கள்?",
}
_WELCOME = (
    "Welcome! I'm your **Lanka Commute Assistant** 🚂\n\n"
    "I can help you plan train and bus journeys across Sri Lanka — "
    "ask me in **English**, **Sinhala (සිංහල)**, or **Tamil (தமிழ்)**.\n\n"
    "Where would you like to travel today?"
)


def _lang(intent: dict) -> str:
    return intent.get("language", "en")


def _ask_clarification(intent: dict) -> str | None:
    """Return a clarifying question for whichever field is missing, or None."""
    lang = _lang(intent)
    origin = intent.get("origin")
    destination = intent.get("destination")

    if not origin and not destination:
        return _ASK_BOTH.get(lang, _ASK_BOTH["en"])
    if not origin:
        tmpl = _ASK_ORIGIN.get(lang, _ASK_ORIGIN["en"])
        return tmpl.format(destination=destination)
    if not destination:
        tmpl = _ASK_DESTINATION.get(lang, _ASK_DESTINATION["en"])
        return tmpl.format(origin=origin)
    return None


def _intent_changed(old: dict | None, new: dict) -> bool:
    """Return True if any journey-relevant field changed."""
    if old is None:
        return True
    return any(
        old.get(k) != new.get(k)
        for k in ("origin", "destination", "requested_time", "preferred_mode")
    )


def _render_plan_components(state: dict) -> None:
    """Render route cards, disruption banner, all-options expander, trace."""
    disruption = state.get("disruption_status", {})
    has_disruption = bool(disruption and disruption.get("level") != "clear")

    render_disruption_banner(disruption)

    if has_disruption and state.get("alternative_route"):
        col_orig, col_alt = st.columns(2)
        with col_orig:
            render_route_card(state.get("candidate_route"), title="Original Route (Disrupted)")
        with col_alt:
            render_route_card(state.get("alternative_route"), title="✅ Alternative Route")
    elif state.get("candidate_route"):
        render_route_card(state.get("candidate_route"), title="Your Route")

    candidate_routes: list[dict] = state.get("candidate_routes", [])
    if len(candidate_routes) > 1:
        with st.expander(f"Show all {len(candidate_routes)} options from Google Maps"):
            for i, r in enumerate(candidate_routes):
                label = r.get("description") or r.get("line") or r.get("route_id", "—")
                st.markdown(f"**Option {i + 1}** — {label}")
                dep = (r.get("departure_times") or ["—"])[0]
                arr = (r.get("arrival_times") or ["—"])[-1]
                st.caption(
                    f"Departs {dep} · Arrives {arr} · {len(r.get('stops', []))} stops"
                )
                if i < len(candidate_routes) - 1:
                    st.divider()

    if state.get("trace"):
        render_agent_trace(state["trace"])

    if state.get("error"):
        with st.expander("⚠️ Agent note"):
            st.warning(state["error"])


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🚂 Lanka Commute")
    st.caption("AGENTRIX 2026 · Team 23 · AlphaZero")
    st.divider()

    # Current journey context display
    intent_now = st.session_state.current_intent
    if intent_now.get("origin") or intent_now.get("destination"):
        st.subheader("Current Journey")
        if intent_now.get("origin"):
            st.caption(f"From: **{intent_now['origin']}**")
        if intent_now.get("destination"):
            st.caption(f"To: **{intent_now['destination']}**")
        if intent_now.get("requested_time"):
            st.caption(f"Time: **{intent_now['requested_time']}**")
        if intent_now.get("preferred_mode"):
            st.caption(f"Mode: **{intent_now['preferred_mode'].title()}**")
        st.divider()

    if st.button("🆕 New Journey", use_container_width=True):
        st.session_state.messages = []
        st.session_state.current_intent = {}
        st.session_state.last_planned_intent = None
        st.rerun()

    st.divider()
    st.subheader("Demo Controls")
    st.caption("Activate a disruption scenario to trigger the replanning flow.")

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
    st.caption("Example openers:")
    st.code("I want to go to Kandy", language=None)
    st.code("ට්‍රේන් එකෙන් කෑගල්ල ට යන්නේ කොහොමද?", language=None)
    st.code("கண்டிக்கு எப்படி போவது?", language=None)

# ── Main chat area ─────────────────────────────────────────────────────────────
st.title("🚂 Lanka Commute Assistant")
st.caption("Ask about trains and buses across Sri Lanka — in English, Sinhala, or Tamil.")

# Show welcome message when conversation is empty
if not st.session_state.messages:
    with st.chat_message("assistant"):
        st.markdown(_WELCOME)

# Render full chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

        # Re-render English translation expander for non-English plan messages
        if msg.get("english_translation") and msg.get("language", "en") != "en":
            with st.expander("🇬🇧 English translation"):
                st.markdown(msg["english_translation"])

        # Re-render plan components (route cards, etc.) for assistant plan messages
        if msg.get("agent_state"):
            _render_plan_components(msg["agent_state"])

# ── Chat input ─────────────────────────────────────────────────────────────────
if prompt := st.chat_input("Ask about your journey…"):

    # 1. Show the user's message immediately
    with st.chat_message("user"):
        st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})

    # 2. Parse intent
    with st.chat_message("assistant"):
        with st.spinner("Thinking…"):
            current = st.session_state.current_intent

            try:
                if current:
                    # Subsequent turn: merge update with accumulated context
                    intent = parse_update(prompt, current)
                else:
                    # First turn: full parse
                    intent = parse_query(prompt)
            except OffTopicQueryError:
                off_topic_msg = (
                    "I can only help with public transport journeys in Sri Lanka. "
                    "Please ask about a train or bus route. 🚌🚂"
                )
                st.markdown(off_topic_msg)
                st.session_state.messages.append({"role": "assistant", "content": off_topic_msg})
                st.stop()
            except NLUParseError as exc:
                err_msg = f"Sorry, I couldn't understand that. Could you rephrase? _(error: {exc})_"
                st.markdown(err_msg)
                st.session_state.messages.append({"role": "assistant", "content": err_msg})
                st.stop()

        # 3. Update accumulated intent in session
        new_intent: dict = {
            "origin": intent.origin,
            "destination": intent.destination,
            "requested_time": intent.requested_time,
            "preferred_mode": intent.preferred_mode,
            "language": str(intent.language),
        }

        # Handle "start over" (all fields null after update)
        if (
            current
            and not new_intent.get("origin")
            and not new_intent.get("destination")
        ):
            st.session_state.current_intent = {}
            st.session_state.last_planned_intent = None
            restart_msg = "Sure, let's start fresh! Where would you like to travel? 🚉"
            st.markdown(restart_msg)
            st.session_state.messages.append({"role": "assistant", "content": restart_msg})
            st.stop()

        st.session_state.current_intent = new_intent

        # 4. Check what we still need
        clarification = _ask_clarification(new_intent)
        if clarification:
            st.markdown(clarification)
            st.session_state.messages.append({"role": "assistant", "content": clarification})
            st.stop()

        # 5. We have origin + destination — check if plan needs to be (re-)run
        last = st.session_state.last_planned_intent
        if not _intent_changed(last, new_intent):
            same_plan_msg = (
                f"Your journey from **{new_intent['origin']}** to "
                f"**{new_intent['destination']}** is still planned above. "
                f"Want to change the **time**, **mode**, or **destination**?"
            )
            st.markdown(same_plan_msg)
            st.session_state.messages.append({"role": "assistant", "content": same_plan_msg})
            st.stop()

        # 6. Run the planning graph
        with st.spinner("Finding your route…"):
            try:
                state = run_commute_agent_from_intent(new_intent)
            except Exception as exc:
                err = f"Agent error: {exc}"
                st.error(err, icon="❌")
                st.session_state.messages.append({"role": "assistant", "content": err})
                st.stop()

        st.session_state.last_planned_intent = new_intent

        # 7. Build response text and render
        native = state.get("final_response_native", "")
        english = state.get("final_response_en", "")
        lang = new_intent.get("language", "en")

        # Primary text: native response (same as English when lang=en)
        response_text = native or english

        # Language chip
        lang_map = {"si": "🇱🇰 Sinhala", "ta": "🇱🇰 Tamil", "en": "🇬🇧 English"}
        st.caption(f"Detected language: **{lang_map.get(lang, lang)}**")

        st.markdown(response_text)

        # English translation expander for non-English responses
        english_translation: str | None = None
        if lang != "en" and english:
            with st.expander("🇬🇧 English translation"):
                st.markdown(english)
            english_translation = english

        # Route cards, disruption banners, all-options, trace
        _render_plan_components(state)

        # 8. Persist to message history (includes agent_state for re-render)
        st.session_state.messages.append({
            "role": "assistant",
            "content": response_text,
            "language": lang,
            "english_translation": english_translation,
            "agent_state": state,
        })
