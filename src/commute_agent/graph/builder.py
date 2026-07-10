"""
LangGraph StateGraph construction.

Graph topology:
  [START]
     |
  planner ──(error/no route)──► responder ──► [END]
     |
  bus_rag
     |
  train_rag
     |
  ranker
     |
  uber
     |
  monitor
     |
  +──────────────────────────────+
  | level==CLEAR                 | level!=CLEAR
  v                              v
responder                     replanner
  |                              |
[END]                     (loop back to monitor,
                           max MAX_REPLAN_ATTEMPTS)
                                 |
                            (cap reached)
                                 v
                           responder ──► [END]

Public API:
  run_commute_agent(user_query)          -> AgentState
  run_commute_agent_from_intent(intent)  -> AgentState
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from commute_agent.core.config import get_settings
from commute_agent.core.logging import get_logger, setup_logging
from commute_agent.domain.enums import DisruptionLevel
from commute_agent.graph.nodes.bus_rag import bus_rag_node
from commute_agent.graph.nodes.monitor import monitor_node
from commute_agent.graph.nodes.planner import planner_node
from commute_agent.graph.nodes.ranker import ranker_node
from commute_agent.graph.nodes.replanner import replanner_node
from commute_agent.graph.nodes.responder import responder_node
from commute_agent.graph.nodes.train_rag import train_rag_node
from commute_agent.graph.nodes.uber import uber_node
from commute_agent.graph.state import AgentState

logger = get_logger(__name__)


def _route_after_planner(state: AgentState) -> str:
    """If planner hit an unrecoverable error, skip to responder."""
    if state.get("error") and not state.get("candidate_route"):
        return "responder"
    return "bus_rag"


def _route_after_monitor(state: AgentState) -> str:
    """Conditional edge: clear -> responder, disrupted -> replanner (if cap not hit)."""
    settings = get_settings()
    disruption = state.get("disruption_status", {})
    level = disruption.get("level", DisruptionLevel.CLEAR) if disruption else DisruptionLevel.CLEAR

    if level == DisruptionLevel.CLEAR:
        return "responder"

    replan_attempts = state.get("replan_attempts", 0)
    if replan_attempts >= settings.max_replan_attempts:
        logger.warning(
            "Max replan attempts (%d) reached — routing to responder.",
            settings.max_replan_attempts,
        )
        return "responder"

    return "replanner"


def _route_after_replanner(state: AgentState) -> str:
    """After replanning, always loop back to monitor to check the new route."""
    return "monitor"


def build_graph() -> StateGraph:
    """Construct and compile the LangGraph StateGraph."""
    graph = StateGraph(AgentState)

    # Register all nodes
    graph.add_node("planner", planner_node)
    graph.add_node("bus_rag", bus_rag_node)
    graph.add_node("train_rag", train_rag_node)
    graph.add_node("ranker", ranker_node)
    graph.add_node("uber", uber_node)
    graph.add_node("monitor", monitor_node)
    graph.add_node("replanner", replanner_node)
    graph.add_node("responder", responder_node)

    # Entry point
    graph.add_edge(START, "planner")

    # Planner -> conditional (error short-circuit or enrichment pipeline)
    graph.add_conditional_edges(
        "planner",
        _route_after_planner,
        {"bus_rag": "bus_rag", "responder": "responder"},
    )

    # Enrichment pipeline (linear)
    graph.add_edge("bus_rag", "train_rag")
    graph.add_edge("train_rag", "ranker")
    graph.add_edge("ranker", "uber")
    graph.add_edge("uber", "monitor")

    # Monitor -> conditional (clear or disrupted)
    graph.add_conditional_edges(
        "monitor",
        _route_after_monitor,
        {"responder": "responder", "replanner": "replanner"},
    )

    # Replanner -> back to Monitor (loop, bounded by cap in _route_after_monitor)
    graph.add_conditional_edges(
        "replanner",
        _route_after_replanner,
        {"monitor": "monitor"},
    )

    # Responder -> END
    graph.add_edge("responder", END)

    return graph.compile()


# Compiled graph singleton (lazy — only built when first needed)
_graph = None


def _get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph


def run_commute_agent(user_query: str) -> AgentState:
    """
    Run the full commute agent pipeline from a raw user query.

    Args:
        user_query: Raw text from the commuter in any supported language.

    Returns:
        Populated AgentState with final_response_native, final_response_en,
        ranked_routes, tts_audio, and trace.
    """
    logger.info("run_commute_agent: query=%r", user_query[:80])

    initial_state: AgentState = {
        "user_query": user_query,
        "trace": [],
        "replan_attempts": 0,
        "candidate_routes": [],
        "candidate_route": None,
        "ranked_routes": [],
        "uber_options": None,
        "uber_last_mile": None,
        "uber_last_mile_distance_m": None,
        "last_mile_transit_leg": None,
        "tts_audio": None,
        "disruption_status": None,
        "alternative_route": None,
        "original_disruption": None,
        "language": "en",
        "origin": None,
        "destination": None,
        "requested_time": None,
        "expected_arrival_time": None,
        "preferred_mode": None,
        "final_response_native": "",
        "final_response_en": "",
        "error": None,
    }

    graph = _get_graph()
    result: AgentState = graph.invoke(initial_state)

    logger.info("Agent finished. Trace: %s", result.get("trace", []))
    return result


def run_commute_agent_from_intent(intent: dict) -> AgentState:
    """
    Run the planning graph with a pre-parsed intent (conversational mode).

    The planner node detects that origin + destination are already set and
    skips the NLU parse step, going straight to Google Maps route discovery.

    Args:
        intent: dict with keys: origin, destination, requested_time,
                expected_arrival_time, preferred_mode, language.
    """
    logger.info(
        "run_commute_agent_from_intent: %r -> %r",
        intent.get("origin"), intent.get("destination"),
    )

    initial_state: AgentState = {
        "user_query": f"{intent.get('origin', '')} to {intent.get('destination', '')}",
        "language": intent.get("language", "en"),
        "origin": intent.get("origin"),
        "destination": intent.get("destination"),
        "requested_time": intent.get("requested_time"),
        "expected_arrival_time": intent.get("expected_arrival_time"),
        "preferred_mode": intent.get("preferred_mode"),
        "trace": [],
        "replan_attempts": 0,
        "candidate_routes": [],
        "candidate_route": None,
        "ranked_routes": [],
        "uber_options": None,
        "uber_last_mile": None,
        "uber_last_mile_distance_m": None,
        "last_mile_transit_leg": None,
        "tts_audio": None,
        "disruption_status": None,
        "alternative_route": None,
        "original_disruption": None,
        "final_response_native": "",
        "final_response_en": "",
        "error": None,
    }

    graph = _get_graph()
    result: AgentState = graph.invoke(initial_state)

    logger.info("Agent finished. Trace: %s", result.get("trace", []))
    return result


def main() -> None:
    """Quick CLI smoke-test."""
    setup_logging()
    result = run_commute_agent("What time is the morning train from Colombo to Kandy?")
    print("\n=== Agent Result ===")
    print("Native :", result.get("final_response_native"))
    print("English:", result.get("final_response_en"))
    print("Trace  :", result.get("trace"))


if __name__ == "__main__":
    main()
