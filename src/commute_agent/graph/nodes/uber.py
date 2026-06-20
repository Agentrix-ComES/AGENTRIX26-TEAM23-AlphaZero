"""
Uber node — suggests ride-hailing options via RideService.

Triggers in two scenarios:
1. No transit routes found (candidate_routes is empty or all miss deadline) —
   full Uber journey from origin to destination.
2. Train/bus journey found but there is a last-mile gap > 1 km (not yet implemented
   via Google Maps distance; heuristic: multi-leg journeys with a final WALKING leg).

ride_service.py lives at the repo root, so we add the repo root to sys.path.
"""

from __future__ import annotations

import sys
from pathlib import Path

from commute_agent.core.logging import get_logger
from commute_agent.graph.state import AgentState

logger = get_logger(__name__)

NODE_NAME = "uber"

# ride_service.py is at repo root (not installed as a package)
_REPO_ROOT = Path(__file__).parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _get_ride_quotes(pickup: str, dropoff: str) -> list[dict]:
    """Call RideService and return JSON-friendly quote dicts."""
    try:
        from ride_service import RideService, quote_to_dict  # noqa: PLC0415
        svc = RideService()
        quotes = svc.get_estimates(pickup, dropoff)
        return [quote_to_dict(q) for q in quotes if q.available]
    except Exception as exc:
        logger.warning("[%s] RideService failed: %s", NODE_NAME, exc)
        return []


def _all_miss_deadline(ranked_routes: list[dict], deadline: str | None) -> bool:
    """Return True if every ranked route arrives after the deadline."""
    if not deadline or not ranked_routes:
        return False
    try:
        from datetime import datetime
        dl = datetime.strptime(deadline, "%H:%M")
        for route in ranked_routes:
            arrs = route.get("arrival_times") or []
            if not arrs:
                return False
            try:
                arr = datetime.strptime(arrs[-1].replace(" (next day)", ""), "%H:%M")
                if arr <= dl:
                    return False
            except ValueError:
                return False
        return True
    except ValueError:
        return False


def _has_last_mile_gap(candidate_route: dict | None) -> bool:
    """Detect a walking/gap leg at the end of a multi-leg journey."""
    if not candidate_route:
        return False
    desc = candidate_route.get("description", "")
    # If description mentions "walk" or ends without an alighting stop, flag it
    return "walk" in desc.lower() or "walking" in desc.lower()


def uber_node(state: AgentState) -> AgentState:
    """
    Populate uber_options and/or uber_last_mile in state when transit gaps exist.

    Reads:  candidate_routes, ranked_routes, candidate_route, origin, destination,
            expected_arrival_time
    Writes: uber_options (full-trip quotes when no transit fits),
            uber_last_mile (last-leg quotes when transit found but has gap)
    """
    trace = list(state.get("trace", []))
    trace.append(NODE_NAME)

    origin = state.get("origin", "")
    destination = state.get("destination", "")
    candidate_routes: list[dict] = state.get("candidate_routes", [])
    ranked_routes: list[dict] = state.get("ranked_routes", [])
    candidate_route: dict | None = state.get("candidate_route")
    deadline = state.get("expected_arrival_time")

    updates: dict = {"trace": trace, "uber_options": None, "uber_last_mile": None}

    no_transit = len(candidate_routes) == 0
    all_missed = _all_miss_deadline(ranked_routes, deadline)

    if no_transit or all_missed:
        reason = "no transit routes found" if no_transit else "all routes miss arrival deadline"
        logger.info("[%s] Getting full-trip Uber quotes (%s).", NODE_NAME, reason)
        quotes = _get_ride_quotes(origin, destination)
        if quotes:
            updates["uber_options"] = quotes
            logger.info("[%s] Got %d Uber quotes for %r -> %r", NODE_NAME, len(quotes), origin, destination)
        else:
            logger.warning("[%s] No Uber quotes returned.", NODE_NAME)
    elif _has_last_mile_gap(candidate_route):
        # Last-mile: the route ends at a station, user still needs to reach destination
        last_stop = (candidate_route.get("stops") or [destination])[-1]
        logger.info(
            "[%s] Last-mile gap detected — getting Uber quotes from %r to %r",
            NODE_NAME, last_stop, destination,
        )
        quotes = _get_ride_quotes(last_stop, destination)
        if quotes:
            updates["uber_last_mile"] = quotes
    else:
        logger.info("[%s] Good transit routes found — no Uber needed.", NODE_NAME)

    return {**state, **updates}
