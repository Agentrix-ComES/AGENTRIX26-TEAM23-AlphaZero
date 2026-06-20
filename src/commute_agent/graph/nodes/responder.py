"""
Responder node — terminal node that builds the bilingual final response.

Reads:  language, candidate_route, disruption_status, alternative_route
Writes: final_response_native, final_response_en
"""

from __future__ import annotations

from commute_agent.core.logging import get_logger
from commute_agent.graph.state import AgentState
from commute_agent.nlu.responder import generate_response

logger = get_logger(__name__)

NODE_NAME = "responder"


def responder_node(state: AgentState) -> AgentState:
    """
    Generate bilingual response and write it into state.

    Always produces both final_response_native and final_response_en.
    Handles gracefully if the state contains an error from an earlier node.
    """
    trace = list(state.get("trace", []))
    trace.append(NODE_NAME)

    logger.info("[%s] Generating response (language=%r)", NODE_NAME, state.get("language"))

    # If an upstream node set an error, propagate a clean response
    if state.get("error") and not state.get("candidate_route"):
        error_msg = state["error"]
        return {
            **state,
            "trace": trace,
            "final_response_native": error_msg,
            "final_response_en": error_msg,
        }

    response = generate_response(dict(state))

    return {
        **state,
        "trace": trace,
        "final_response_native": response["final_response_native"],
        "final_response_en": response["final_response_en"],
    }
