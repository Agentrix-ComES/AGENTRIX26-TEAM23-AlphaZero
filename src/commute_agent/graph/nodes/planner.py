"""
Planner node — first node in the graph.

Responsibilities:
1. Parse the raw user_query into structured intent (calls NLU).
2. Retrieve the best candidate route from the RAG layer.
3. Populate: language, origin, destination, requested_time, candidate_route in state.
"""

from __future__ import annotations

from commute_agent.core.config import get_settings
from commute_agent.core.exceptions import NLUParseError, OffTopicQueryError, RouteNotFoundError
from commute_agent.core.logging import get_logger
from commute_agent.graph.state import AgentState
from commute_agent.nlu.parser import parse_query
from commute_agent.tools.route_tool import get_routes

logger = get_logger(__name__)

NODE_NAME = "planner"


def planner_node(state: AgentState) -> AgentState:
    """
    LangGraph node function — receives state, returns updated state dict.

    On NLU failure: stores error in state and returns early (graph routes to responder).
    On route not found: stores error and returns early.
    """
    trace = list(state.get("trace", []))
    trace.append(NODE_NAME)
    logger.info("[%s] Processing query: %r", NODE_NAME, state.get("user_query", "")[:60])

    # ── Step 1: Parse the query ────────────────────────────────────────────────
    try:
        intent = parse_query(state["user_query"])
    except OffTopicQueryError as exc:
        logger.warning("[%s] Off-topic query: %s", NODE_NAME, exc)
        return {
            **state,
            "trace": trace,
            "language": "en",
            "error": "Your query doesn't seem to be about train travel. Please ask about a journey.",
            "final_response_native": "Your query doesn't seem to be about train travel.",
            "final_response_en": "Your query doesn't seem to be about train travel.",
        }
    except NLUParseError as exc:
        logger.error("[%s] NLU parse failed: %s", NODE_NAME, exc)
        return {
            **state,
            "trace": trace,
            "language": "en",
            "error": str(exc),
        }

    state_update: AgentState = {
        **state,
        "trace": trace,
        "language": intent.language,
        "origin": intent.origin,
        "destination": intent.destination,
        "requested_time": intent.requested_time,
        "replan_attempts": state.get("replan_attempts", 0),
    }

    # ── Step 2: Retrieve candidate routes ─────────────────────────────────────
    try:
        routes = get_routes(
            query_text=state["user_query"],
            origin=intent.origin,
            destination=intent.destination,
            time=intent.requested_time,
        )
        # Pick the first (best) route as the candidate
        best = routes[0]
        state_update["candidate_route"] = best.model_dump()
        logger.info("[%s] Candidate route: train_id=%r", NODE_NAME, best.train_id)
    except RouteNotFoundError as exc:
        logger.warning("[%s] No route found: %s", NODE_NAME, exc)
        state_update["error"] = str(exc)

    return state_update
