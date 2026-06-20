"""
Google Maps Directions API tool — transit route discovery for the Planner node.

Calls the Directions API with mode=transit and alternatives=True, then maps
each transit route to a RouteOption. Handles both train and bus legs.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

import googlemaps

from commute_agent.core.config import get_settings
from commute_agent.core.exceptions import RouteNotFoundError
from commute_agent.core.logging import get_logger
from commute_agent.domain.enums import TransitMode
from commute_agent.domain.models import RouteOption

logger = get_logger(__name__)

_RAIL_VEHICLE_TYPES = {
    "HEAVY_RAIL", "COMMUTER_TRAIN", "RAIL", "SUBWAY",
    "METRO_RAIL", "TRAM", "MONORAIL", "FUNICULAR",
}


def _client() -> googlemaps.Client:
    settings = get_settings()
    key = settings.google_maps_api_key or settings.google_api_key
    return googlemaps.Client(key=key)


def _parse_departure_time(time_str: Optional[str]) -> datetime:
    """Convert HH:MM string to today's datetime, or return now if absent."""
    if not time_str:
        return datetime.now()
    today = date.today()
    hour, minute = map(int, time_str.split(":"))
    return datetime(today.year, today.month, today.day, hour, minute)


def _unix_to_hhmm(unix_ts: int) -> str:
    return datetime.fromtimestamp(unix_ts).strftime("%H:%M")


def _extract_route(gmaps_route: dict, route_idx: int) -> Optional[RouteOption]:
    """
    Convert one Google Maps route dict into a RouteOption.

    Each TRANSIT step becomes one leg. Per-leg route numbers, boarding stops,
    and alighting stops are captured and included in the description.
    Walking steps are ignored. Returns None if there are no transit steps.
    """
    stops: list[str] = []
    times: list[str] = []
    leg_descriptions: list[str] = []
    primary_transit_mode = TransitMode.BUS
    primary_line = ""
    primary_vehicle = ""

    for leg in gmaps_route.get("legs", []):
        for step in leg.get("steps", []):
            if step.get("travel_mode") != "TRANSIT":
                continue

            details = step.get("transit_details", {})
            dep_stop = details.get("departure_stop", {}).get("name", "")
            arr_stop = details.get("arrival_stop", {}).get("name", "")
            dep_unix = details.get("departure_time", {}).get("value", 0)
            arr_unix = details.get("arrival_time", {}).get("value", 0)
            dep_text = details.get("departure_time", {}).get("text", "")
            arr_text = details.get("arrival_time", {}).get("text", "")
            dep_hhmm = _unix_to_hhmm(dep_unix) if dep_unix else dep_text
            arr_hhmm = _unix_to_hhmm(arr_unix) if arr_unix else arr_text

            line = details.get("line", {})
            line_name = line.get("name", "")
            short_name = line.get("short_name", "")
            veh_type = line.get("vehicle", {}).get("type", "BUS")
            is_rail = veh_type in _RAIL_VEHICLE_TYPES

            if not primary_line:
                primary_line = line_name or short_name
                primary_vehicle = veh_type
            if is_rail:
                primary_transit_mode = TransitMode.TRAIN

            # Build the ordered stop list (deduped at transfer points)
            if not stops:
                stops.append(dep_stop)
                times.append(dep_hhmm)
            elif stops[-1] != dep_stop:
                stops.append(dep_stop)
                times.append(dep_hhmm)
            stops.append(arr_stop)
            times.append(arr_hhmm)

            # Per-leg boarding instruction
            mode_label = "Train" if is_rail else "Bus"
            route_ref = f"No.{short_name} ({line_name})" if short_name else f"({line_name})"
            leg_descriptions.append(
                f"{mode_label} {route_ref} — "
                f"Board at {dep_stop}, Alight at {arr_stop} "
                f"({dep_text} - {arr_text})"
            )

    if not stops or not leg_descriptions:
        return None

    if len(leg_descriptions) == 1:
        description = leg_descriptions[0]
    else:
        steps_str = "\n".join(
            f"  Step {i + 1}: {leg}" for i, leg in enumerate(leg_descriptions)
        )
        description = f"{len(leg_descriptions)}-leg journey:\n{steps_str}"

    return RouteOption(
        route_id=f"GMAPS-{route_idx}",
        line=primary_line,
        stops=stops,
        departure_times=times,
        arrival_times=times,
        days_of_operation=["daily"],
        transit_mode=primary_transit_mode,
        vehicle_type=primary_vehicle,
        description=description,
    )


def get_transit_routes(
    origin: str,
    destination: str,
    departure_time: Optional[str] = None,
) -> list[RouteOption]:
    """
    Discover all transit routes from origin to destination via Google Maps.

    Raises RouteNotFoundError if the API call fails or returns no transit routes.
    """
    dep_dt = _parse_departure_time(departure_time)
    logger.info("Google Maps query: %r → %r at %s", origin, destination, dep_dt.strftime("%H:%M"))

    try:
        results = _client().directions(
            origin=origin,
            destination=destination,
            mode="transit",
            alternatives=True,
            departure_time=dep_dt,
        )
    except Exception as exc:
        logger.error("Google Maps API error: %s", exc)
        raise RouteNotFoundError(f"Google Maps API call failed: {exc}") from exc

    if not results:
        raise RouteNotFoundError(f"No transit routes found: {origin!r} → {destination!r}")

    routes: list[RouteOption] = []
    for idx, result in enumerate(results):
        route = _extract_route(result, idx)
        if route is not None:
            routes.append(route)

    if not routes:
        raise RouteNotFoundError(f"No transit legs found: {origin!r} → {destination!r}")

    logger.info("Found %d transit route(s) via Google Maps", len(routes))
    return routes
