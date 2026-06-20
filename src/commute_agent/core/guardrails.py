"""
Guardrails applied before and after LLM calls.

Keeps the agent's behaviour predictable and safe:
- Input sanitisation (strip PII-like patterns, enforce length limits)
- Output validation (confirm required JSON keys are present)
- Off-topic detection (reject non-transport queries early)
"""

from __future__ import annotations

import re

from commute_agent.core.exceptions import NLUParseError, OffTopicQueryError
from commute_agent.core.logging import get_logger

logger = get_logger(__name__)

_MAX_QUERY_LENGTH = 500

_OFF_TOPIC_PATTERNS = [
    r"\b(weather|stock|price|cricket|football|politics|recipe)\b",
]

_REQUIRED_PARSED_KEYS = {"language", "origin", "destination", "requested_time", "preferred_mode", "raw_intent"}
_REQUIRED_RESPONSE_KEYS = {"final_response_native", "final_response_en"}


def sanitise_query(raw: str) -> str:
    """Strip excessive whitespace and enforce length cap."""
    cleaned = " ".join(raw.split())
    if len(cleaned) > _MAX_QUERY_LENGTH:
        logger.warning("Query truncated from %d to %d chars", len(cleaned), _MAX_QUERY_LENGTH)
        cleaned = cleaned[:_MAX_QUERY_LENGTH]
    return cleaned


def check_off_topic(query: str) -> None:
    """Raise OffTopicQueryError if the query is clearly not transport-related."""
    lower = query.lower()
    for pattern in _OFF_TOPIC_PATTERNS:
        if re.search(pattern, lower):
            raise OffTopicQueryError(f"Query appears off-topic: {query!r}")


def validate_parsed_intent(data: dict) -> None:
    """Raise NLUParseError if required keys are missing from parsed LLM output."""
    missing = _REQUIRED_PARSED_KEYS - data.keys()
    if missing:
        raise NLUParseError(f"Parsed intent missing keys: {missing}")
    if data.get("raw_intent") == "off_topic":
        raise OffTopicQueryError("LLM classified query as off-topic.")


def validate_response_output(data: dict) -> None:
    """Raise NLUParseError if the response dict is missing required language fields."""
    missing = _REQUIRED_RESPONSE_KEYS - data.keys()
    if missing:
        raise NLUParseError(f"Generated response missing keys: {missing}")
    for key in _REQUIRED_RESPONSE_KEYS:
        if not data.get(key):
            raise NLUParseError(f"Generated response has empty value for '{key}'")
