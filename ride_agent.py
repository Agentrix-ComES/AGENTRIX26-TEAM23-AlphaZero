"""Agentic ride chatbot: LangGraph graph + Groq LLM over a dummy ride backend.

Graph shape:

    START -> agent --(no tool call)----------------------------> END
                 |--(estimate call)--> safe_tools --------------> agent
                 |--(book call)-----> approval --(yes)--> execute_booking -> agent
                                          |--(no)---> cancel_booking ------> agent

Tool-level human-in-the-loop:
    `get_ride_estimates` is read-only and runs immediately (no prompt to see
    prices). `book_ride` is the only state-changing action, so it pauses at
    `interrupt()` for an explicit yes/no. The interrupt node has NO side effects
    (it only reads the quote to display), so a resume re-running it is safe; the
    actual booking happens once in the separate `execute_booking` node.

"""

from __future__ import annotations

import json
import logging
import os
from typing import Annotated, Optional, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

from ride_service import RideService, quote_to_dict

logger = logging.getLogger(__name__)

load_dotenv()

if not os.getenv("GROQ_API_KEY"):
    raise RuntimeError(
        "GROQ_API_KEY is not set. Add it to a .env file in this directory as "
        "`GROQ_API_KEY=your_key`"
    )

MODEL = "llama-3.3-70b-versatile"

SYSTEM_PROMPT = (
    "You are a ride-booking assistant. Your ONLY job is helping the user book a "
    "ride. Decline anything unrelated.\n"
    "Supported vehicles: bike, tuk (tuk-tuk), car.\n"
    "Flow:\n"
    "1. Get the pickup and dropoff. Ask for whatever is missing — never invent a "
    "location.\n"
    "2. Call get_ride_estimates. Present each option's price, ETA and whether it "
    "is available, in clear terms.\n"
    "3. Only after the user picks an option AND confirms, call book_ride with that "
    "option's quote_id. A separate approval step will double-check before booking.\n"
    "Call at most one tool per turn."
)


# tool schemas 


class GetRideEstimates(BaseModel):
    """Get price, ETA and availability for a ride between two places."""

    pickup: str = Field(description="Where the rider starts from.")
    dropoff: str = Field(description="Where the rider wants to go.")
    vehicle_type: Optional[str] = Field(
        default=None, description="bike, tuk, or car. Omit to compare all options."
    )


class BookRide(BaseModel):
    """Book a ride for a quote the user has chosen and confirmed."""

    quote_id: str = Field(description="quote_id of the chosen option from a prior estimate.")


class RideState(TypedDict):
    messages: Annotated[list, add_messages]
    approved: Optional[bool]

