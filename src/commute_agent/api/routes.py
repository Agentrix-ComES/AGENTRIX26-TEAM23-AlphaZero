"""FastAPI route handlers."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from commute_agent.api.schemas import AgentResponse, QueryRequest
from commute_agent.core.logging import get_logger
from commute_agent.graph.builder import run_commute_agent

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["commute"])


@router.post("/query", response_model=AgentResponse)
async def query_route(body: QueryRequest) -> AgentResponse:
    """
    Main endpoint — accepts a commuter query and returns the full agent state.

    Member 4 can call this from Streamlit via httpx if a separate backend process
    is preferred, or call run_commute_agent() directly in-process.
    """
    try:
        state = run_commute_agent(body.user_query)
    except Exception as exc:
        logger.exception("Unhandled error in run_commute_agent")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return AgentResponse(
        user_query=state.get("user_query", ""),
        language=state.get("language", "en"),
        origin=state.get("origin"),
        destination=state.get("destination"),
        requested_time=state.get("requested_time"),
        candidate_route=state.get("candidate_route"),
        disruption_status=state.get("disruption_status"),
        alternative_route=state.get("alternative_route"),
        final_response_native=state.get("final_response_native", ""),
        final_response_en=state.get("final_response_en", ""),
        trace=state.get("trace", []),
        error=state.get("error"),
    )


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@router.post("/disruptions/{disruption_id}/activate")
async def activate_disruption(disruption_id: str) -> dict:
    """
    Demo helper — activate a disruption scenario by ID.

    TODO(Member 5 / Member 1): Implement by setting `active: true` on the matching
    record in disruptions.json (or an in-memory store) and invalidating the cache.

    Used during the live demo to trigger the replan flow without manual file edits.
    """
    # TODO: implement disruption activation for demo
    from commute_agent.tools.cache import invalidate_all
    invalidate_all()
    return {"message": f"Disruption {disruption_id} activation not yet implemented — cache cleared."}
