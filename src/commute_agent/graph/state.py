"""
Member 2 — Shared AgentState definition.

THIS IS THE SINGLE SOURCE OF TRUTH for field names.
Every node reads from and writes to this object.
Do not add or rename fields without telling the whole team.
"""

from __future__ import annotations

from typing import Any, Optional
from typing_extensions import TypedDict


class AgentState(TypedDict, total=False):
    # ── Input ──────────────────────────────────────────────────────────────────
    user_query: str
    """Raw text from the commuter, in any of the three supported languages."""

    # ── NLU output (Planner node) ──────────────────────────────────────────────
    language: str
    """Detected language code: 'si' | 'ta' | 'en'."""

    origin: Optional[str]
    """Parsed departure station (English name), or None if not provided."""

    destination: Optional[str]
    """Parsed arrival station (English name), or None if not provided."""

    requested_time: Optional[str]
    """Requested departure time in HH:MM 24h format, or None."""

    preferred_mode: Optional[str]
    """User's preferred transit mode: 'train' | 'bus' | None (any)."""

    # ── Route planning (Planner node) ─────────────────────────────────────────
    candidate_routes: list[dict]
    """All transit options returned by Google Maps (train + bus), serialised RouteOption dicts."""

    candidate_route: Optional[dict]
    """Best route selected from candidate_routes before any disruption check."""

    # ── Disruption monitoring (Monitor node) ──────────────────────────────────
    disruption_status: Optional[dict]
    """Output of check_disruption(): {'level': str, 'disruption': dict | None}.
    level is one of: 'clear' | 'delayed' | 'cancelled'."""

    # ── Replanning (Replanner node) ────────────────────────────────────────────
    alternative_route: Optional[dict]
    """Alternative route found by the Replanner; None until replanning is triggered."""

    replan_attempts: int
    """Current replanning iteration count — checked against MAX_REPLAN_ATTEMPTS."""

    # ── Final output (Responder node) ─────────────────────────────────────────
    final_response_native: str
    """Journey answer in the commuter's detected language."""

    final_response_en: str
    """English gloss — always present alongside the native response."""

    # ── Observability ─────────────────────────────────────────────────────────
    trace: list[str]
    """Ordered list of node names that fired — used by the UI trace panel and demo video."""

    error: Optional[str]
    """Human-readable error message if the agent encountered a non-fatal issue."""
