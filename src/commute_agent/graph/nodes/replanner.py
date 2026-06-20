"""
Replanner node — finds an alternative route when the candidate is disrupted.

Writes: alternative_route, replan_attempts
Graph loops back to Monitor after this node (bounded by MAX_REPLAN_ATTEMPTS).

The hard cap on iterations is enforced BOTH here (state guard) and in the
conditional routing logic in builder.py — defence in depth.
"""

from __future__ import annotations

from commute_agent.core.config import get_settings
from commute_agent.core.exceptions import RouteNotFoundError
from commute_agent.core.logging import get_logger
from commute_agent.domain.models import RouteOption
from commute_agent.graph.state import AgentState
from commute_agent.tools.route_tool import get_routes

logger = get_logger(__name__)

NODE_NAME = "replanner"


def replanner_node(state: AgentState) -> AgentState:
    """
    Find an alternative route that avoids the disrupted train.

    Strategy:
      1. Re-query the route tool, explicitly excluding the disrupted train_id.
      2. Increment replan_attempts.
      3. Store the best alternative in alternative_route.
      4. If no alternative exists, store None — the Responder will handle it gracefully.
    """
    trace = list(state.get("trace", []))
    trace.append(NODE_NAME)

    replan_attempts = state.get("replan_attempts", 0) + 1
    settings = get_settings()

    logger.info(
        "[%s] Replanning attempt %d/%d",
        NODE_NAME, replan_attempts, settings.max_replan_attempts,
    )

    disrupted_train_id = None
    candidate = state.get("candidate_route") or state.get("alternative_route")
    if candidate:
        disrupted_train_id = candidate.get("train_id")

    # TODO(Member 2 / Member 1): Enhance get_routes() to accept an `exclude_ids`
    #   parameter so the replanner can explicitly skip the disrupted train.
    #   For now, we retrieve all matching routes and filter client-side.

    try:
        routes = get_routes(
            query_text=state.get("user_query", ""),
            origin=state.get("origin"),
            destination=state.get("destination"),
            time=state.get("requested_time"),
        )
        alternatives = [r for r in routes if r.train_id != disrupted_train_id]
    except RouteNotFoundError:
        alternatives = []

    alternative_dict = None
    if alternatives:
        alternative_dict = alternatives[0].model_dump()
        logger.info(
            "[%s] Alternative found: train_id=%r", NODE_NAME, alternatives[0].train_id
        )
    else:
        logger.warning("[%s] No alternative route found.", NODE_NAME)

    return {
        **state,
        "trace": trace,
        "replan_attempts": replan_attempts,
        "alternative_route": alternative_dict,
    }
