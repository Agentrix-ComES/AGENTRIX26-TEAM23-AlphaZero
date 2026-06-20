"""Pydantic models for NLU input/output — strict schemas so parsing never fails silently."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, field_validator

from commute_agent.domain.enums import Language


class ParsedIntent(BaseModel):
    """Structured journey intent extracted from a raw multilingual user query."""

    language: Language
    origin: Optional[str] = None
    destination: Optional[str] = None
    requested_time: Optional[str] = None  # HH:MM 24h, or None
    preferred_mode: Optional[str] = None  # "train" | "bus" | None (any)
    raw_intent: str = ""

    @field_validator("requested_time", mode="before")
    @classmethod
    def normalise_time(cls, v: Optional[str]) -> Optional[str]:
        """Accept 'null', empty string, or None — normalise all to None."""
        if v in (None, "null", ""):
            return None
        return v

    @field_validator("origin", "destination", mode="before")
    @classmethod
    def normalise_station(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, "null", ""):
            return None
        return v.strip().title()

    @field_validator("preferred_mode", mode="before")
    @classmethod
    def normalise_mode(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, "null", "", "any"):
            return None
        return v.lower().strip()
