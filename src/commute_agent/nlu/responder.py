"""
Member 3 — Multilingual response generator.

generate_response(state) → dict with keys:
  final_response_native  — answer in the commuter's detected language
  final_response_en      — English gloss (always present, never behind a toggle)

Produces distinct templates for clear vs disrupted routes.
"""

from __future__ import annotations

import json

from langchain_groq import ChatGroq
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed

from commute_agent.core.config import get_settings
from commute_agent.core.exceptions import NLUParseError
from commute_agent.core.guardrails import validate_response_output
from commute_agent.core.logging import get_logger
from commute_agent.domain.enums import DisruptionLevel, Language

logger = get_logger(__name__)

def _invoke_llm(prompt: str) -> dict:
    """Call Gemini with `prompt`, parse the JSON response, return the dict."""
    settings = get_settings()
    llm = ChatGroq(
        model=settings.groq_model,
        temperature=settings.gemini_temperature,
        groq_api_key=settings.groq_api_key,
    )
    raw_text: str = llm.invoke(prompt).content

    # Strip markdown code fences Gemini sometimes adds
    stripped = raw_text.strip()
    if stripped.startswith("```"):
        stripped = stripped.split("\n", 1)[-1]
        stripped = stripped.rsplit("```", 1)[0]
    raw_text = stripped.strip()

    try:
        return json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise NLUParseError(f"LLM returned invalid JSON: {raw_text[:200]}") from exc


# Fallback clarification messages — used when LLM parsing fails
_CLARIFY = {
    Language.SINHALA: "කරුණාකර ඔබගේ ගමනාන්තය සහ ගමන් කරන වේලාව නැවත සඳහන් කරන්න.",
    Language.TAMIL: "தயவுசெய்து உங்கள் பயணத்தின் இலக்கு மற்றும் நேரத்தை மீண்டும் தெரிவிக்கவும்.",
    Language.ENGLISH: "Could you please clarify your destination and preferred travel time?",
}


def generate_response(state: dict) -> dict:
    """
    Build bilingual response text based on current AgentState.

    Always returns both final_response_native and final_response_en.
    Delegates to a distinct prompt template depending on disruption_status.
    """
    language = state.get("language", "en")
    disruption = state.get("disruption_status", {})
    level = disruption.get("level", DisruptionLevel.CLEAR) if disruption else DisruptionLevel.CLEAR

    if level == DisruptionLevel.CLEAR:
        return _generate_clear_response(state, language)
    elif state.get("alternative_route"):
        return _generate_disrupted_response(state, language)
    else:
        return _generate_no_alternative_response(state, language)


@retry(
    retry=retry_if_exception_type(NLUParseError),
    stop=stop_after_attempt(2),
    wait=wait_fixed(1),
    reraise=False,
)
def _generate_clear_response(state: dict, language: str) -> dict:
    """Generate response for a clear, undisrupted route."""
    settings = get_settings()
    route = state.get("candidate_route", {})

    if not route:
        return _clarification_response(language)

    prompt_template: str = settings.prompts_config["respond_clear"]
    prompt = prompt_template.format(
        language=language,
        train_id=route.get("train_id", ""),
        origin=route.get("origin", state.get("origin", "")),
        departure_time=route.get("departure_time", ""),
        destination=route.get("destination", state.get("destination", "")),
        arrival_time=route.get("arrival_time", ""),
    )

    logger.debug("Generating clear-route response in language=%r", language)

    result = _invoke_llm(prompt)
    validate_response_output(result)
    return result


@retry(
    retry=retry_if_exception_type(NLUParseError),
    stop=stop_after_attempt(2),
    wait=wait_fixed(1),
    reraise=False,
)
def _generate_disrupted_response(state: dict, language: str) -> dict:
    """Generate response for a disrupted route that has a valid alternative."""
    settings = get_settings()
    disruption = state.get("disruption_status", {}).get("disruption", {})
    original = state.get("candidate_route", {})
    alternative = state.get("alternative_route", {})

    prompt_template: str = settings.prompts_config["respond_disrupted"]
    prompt = prompt_template.format(
        language=language,
        disruption_type=disruption.get("type", "delay"),
        delay_minutes=disruption.get("delay_minutes", "unknown"),
        original_train_id=original.get("train_id", ""),
        origin=state.get("origin", ""),
        original_departure=original.get("departure_time", ""),
        alt_train_id=alternative.get("train_id", ""),
        alt_departure=alternative.get("departure_time", ""),
        destination=state.get("destination", ""),
        alt_arrival=alternative.get("arrival_time", ""),
    )

    logger.debug("Generating disrupted-route response in language=%r", language)

    result = _invoke_llm(prompt)
    validate_response_output(result)
    return result


def _generate_no_alternative_response(state: dict, language: str) -> dict:
    """Generate response when no alternative route is available."""
    settings = get_settings()
    disruption = state.get("disruption_status", {}).get("disruption", {})

    prompt_template: str = settings.prompts_config["respond_no_alternative"]
    prompt = prompt_template.format(
        language=language,
        disruption_message=disruption.get("message", "Service disrupted."),
    )

    logger.debug("Generating no-alternative response in language=%r", language)

    result = _invoke_llm(prompt)
    validate_response_output(result)
    return result


def _clarification_response(language: str) -> dict:
    """Fallback when the agent lacks enough info to build a real response."""
    msg = _CLARIFY.get(language, _CLARIFY[Language.ENGLISH])
    return {
        "final_response_native": msg,
        "final_response_en": _CLARIFY[Language.ENGLISH],
    }
