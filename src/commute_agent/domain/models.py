"""
Core business entities — the shared language between all modules.

These are pure data classes with no I/O or LLM calls.
All fields use snake_case to match the AgentState contract.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from commute_agent.domain.enums import DisruptionLevel, DisruptionType, Language, TransitMode


class RouteOption(BaseModel):
    """A single schedulable transit journey (train or bus)."""

    route_id: str
    line: str
    stops: list[str]
    departure_times: list[str] = Field(description="HH:MM per stop, index-aligned with stops")
    arrival_times: list[str] = Field(description="HH:MM per stop, index-aligned with stops")
    days_of_operation: list[str]
    transit_mode: TransitMode = TransitMode.TRAIN
    vehicle_type: str = ""
    description: str = ""

    @property
    def origin(self) -> str:
        return self.stops[0]

    @property
    def destination(self) -> str:
        return self.stops[-1]

    @property
    def departure_time(self) -> str:
        return self.departure_times[0]

    @property
    def arrival_time(self) -> str:
        return self.arrival_times[-1]


class DisruptionRecord(BaseModel):
    """Raw entry from disruptions.json — the live feed contract (Member 1 owns)."""

    disruption_id: str
    train_id: str
    affected_segment: str
    type: DisruptionType
    delay_minutes: Optional[int] = None
    active: bool = False
    message: str


class DisruptionStatus(BaseModel):
    """Output of check_disruption() — consumed by the Monitor node."""

    level: DisruptionLevel
    disruption: Optional[DisruptionRecord] = None

    @property
    def is_disrupted(self) -> bool:
        return self.level != DisruptionLevel.CLEAR
