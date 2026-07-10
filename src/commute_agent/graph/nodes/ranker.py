"""
Ranker node — selects the top-5 routes after bus_rag and train_rag enrichment.

Ranking criteria (in priority order):
1. Routes departing at or after requested_time rank above earlier ones.
2. Routes arriving before expected_arrival_time rank above those that miss the deadline.
3. Fewer legs (transfers) is better — a direct route beats a multi-leg one even if
   one of those legs is a train (more transfers means more places a plan can fail).
4. Among routes with the same number of legs, trains rank above buses (more reliable
   schedule) — this only breaks ties, it never overrides the leg-count preference.
5. Earlier arrival time breaks remaining ties.

Writes:
  candidate_route  — the single best route
  candidate_routes — full enriched list (for UI "all options" expander)
  ranked_routes    — top-5 after applying criteria (subset of candidate_routes)
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from commute_agent.core.logging import get_logger
from commute_agent.domain.enums import TransitMode
from commute_agent.graph.state import AgentState

logger = get_logger(__name__)

NODE_NAME = "ranker"

_MAX_RANKED = 5


def _parse_time(t: Optional[str]) -> Optional[datetime]:
    """Parse HH:MM string to datetime (using today's date as anchor)."""
    if not t:
        return None
    clean = t.replace(" (next day)", "").strip()
    for fmt in ("%H:%M", "%I:%M %p", "%I:%M%p"):
        try:
            return datetime.strptime(clean, fmt)
        except ValueError:
            continue
    return None


def _departure_dt(route: dict) -> Optional[datetime]:
    deps = route.get("departure_times") or []
    return _parse_time(deps[0]) if deps else None


def _arrival_dt(route: dict) -> Optional[datetime]:
    arrs = route.get("arrival_times") or []
    return _parse_time(arrs[-1]) if arrs else None


def _leg_count(route: dict) -> int:
    """Count transfer legs — more stops in description implies more legs."""
    desc = route.get("description", "")
    if "Step" in desc:
        import re
        steps = re.findall(r"Step \d+:", desc)
        return len(steps) if steps else 1
    return 1


def _score(
    route: dict,
    requested_dt: Optional[datetime],
    deadline_dt: Optional[datetime],
) -> tuple:
    """
    Return a sort key tuple (lower = better).

    (missed_deadline, before_requested, legs, mode_penalty, arrival_minutes)

    legs comes before mode_penalty deliberately: a direct route must beat a
    multi-leg one regardless of transit mode. mode_penalty only breaks ties
    between routes that already have the same number of legs.
    """
    dep = _departure_dt(route)
    arr = _arrival_dt(route)

    # Penalty 1: departs before requested time
    before_requested = 0
    if requested_dt and dep and dep < requested_dt:
        before_requested = 1

    # Penalty 2: arrives after deadline
    missed_deadline = 0
    if deadline_dt and arr and arr > deadline_dt:
        missed_deadline = 1

    legs = _leg_count(route)

    # Penalty 3 (tiebreaker only): bus > train (train schedules are more reliable)
    mode_penalty = 0 if route.get("transit_mode") == TransitMode.TRAIN.value else 1

    arrival_minutes = arr.hour * 60 + arr.minute if arr else 9999

    return (missed_deadline, before_requested, legs, mode_penalty, arrival_minutes)


def ranker_node(state: AgentState) -> AgentState:
    """
    Rank candidate_routes and select the top-5 best options.

    Reads:  candidate_routes, requested_time, expected_arrival_time
    Writes: ranked_routes, candidate_route (best single route)
    """
    trace = list(state.get("trace", []))
    trace.append(NODE_NAME)

    candidate_routes: list[dict] = state.get("candidate_routes", [])
    requested_time = state.get("requested_time")
    expected_arrival_time = state.get("expected_arrival_time")

    if not candidate_routes:
        logger.info("[%s] No routes to rank.", NODE_NAME)
        return {**state, "trace": trace, "ranked_routes": []}

    requested_dt = _parse_time(requested_time)
    deadline_dt = _parse_time(expected_arrival_time)

    scored = sorted(
        candidate_routes,
        key=lambda r: _score(r, requested_dt, deadline_dt),
    )

    ranked = scored[:_MAX_RANKED]
    best = ranked[0]

    logger.info(
        "[%s] Ranked %d route(s) -> top route_id=%r mode=%r dep=%s arr=%s",
        NODE_NAME,
        len(ranked),
        best.get("route_id"),
        best.get("transit_mode"),
        (best.get("departure_times") or ["—"])[0],
        (best.get("arrival_times") or ["—"])[-1],
    )

    return {
        **state,
        "trace": trace,
        "ranked_routes": ranked,
        "candidate_route": best,
    }
