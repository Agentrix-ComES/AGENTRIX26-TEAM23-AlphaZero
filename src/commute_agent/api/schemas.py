"""Pydantic request/response schemas for the FastAPI layer."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    user_query: str = Field(..., min_length=1, max_length=500)


class AgentResponse(BaseModel):
    user_query: str
    language: str
    origin: Optional[str]
    destination: Optional[str]
    requested_time: Optional[str]
    candidate_route: Optional[dict[str, Any]]
    disruption_status: Optional[dict[str, Any]]
    alternative_route: Optional[dict[str, Any]]
    final_response_native: str
    final_response_en: str
    trace: list[str]
    error: Optional[str]
