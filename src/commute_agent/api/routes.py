"""FastAPI route handlers."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException

from commute_agent.api.schemas import AgentResponse, QueryRequest
from commute_agent.core.config import get_settings
from commute_agent.core.logging import get_logger
from commute_agent.graph.builder import run_commute_agent
from commute_agent.tools.cache import invalidate_all

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["commute"])


@router.post("/query", response_model=AgentResponse)
async def query_route(body: QueryRequest) -> AgentResponse:
    """Main endpoint — accepts a commuter query and returns the full agent state."""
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


def _load_disruptions() -> list[dict]:
    settings = get_settings()
    with open(settings.disruptions_path, encoding="utf-8") as f:
        return json.load(f)


def _save_disruptions(disruptions: list[dict]) -> None:
    settings = get_settings()
    with open(settings.disruptions_path, "w", encoding="utf-8") as f:
        json.dump(disruptions, f, indent=2, ensure_ascii=False)


@router.post("/disruptions/{disruption_id}/activate")
async def activate_disruption(disruption_id: str) -> dict:
    """Demo helper — sets active=true for disruption_id in disruptions.json and
    invalidates the cache so the next disruption check picks it up immediately."""
    disruptions = _load_disruptions()
    match = next((d for d in disruptions if d.get("disruption_id") == disruption_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail=f"Unknown disruption_id: {disruption_id!r}")

    match["active"] = True
    _save_disruptions(disruptions)
    invalidate_all()
    logger.info("Disruption %s activated via API.", disruption_id)
    return {"message": f"Disruption {disruption_id} activated.", "disruption": match}


@router.post("/disruptions/clear")
async def clear_disruptions() -> dict:
    """Demo helper — sets active=false for every disruption and invalidates the cache."""
    disruptions = _load_disruptions()
    for d in disruptions:
        d["active"] = False
    _save_disruptions(disruptions)
    invalidate_all()
    logger.info("All disruptions cleared via API.")
    return {"message": "All disruptions cleared."}
