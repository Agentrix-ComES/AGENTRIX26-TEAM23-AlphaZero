"""
Member 3 — NLU query parser.

parse_query(user_query) → ParsedIntent

Uses Gemini 1.5 Flash with a strict JSON output schema.
Retry once on parse failure, then raise NLUParseError.
"""

from __future__ import annotations

import json

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed

from commute_agent.core.config import get_settings
from commute_agent.core.exceptions import NLUParseError
from commute_agent.core.guardrails import (
    check_off_topic,
    sanitise_query,
    validate_parsed_intent,
)
from commute_agent.core.logging import get_logger
from commute_agent.nlu.models import ParsedIntent

logger = get_logger(__name__)


def parse_query(user_query: str) -> ParsedIntent:
    """
    Parse a raw commuter query (any language) into a structured ParsedIntent.

    Applies input guardrails before calling the LLM, and validates output
    schema strictly — raises NLUParseError if the LLM response cannot be parsed
    after one retry.
    """
    cleaned = sanitise_query(user_query)
    check_off_topic(cleaned)

    try:
        raw_json = _call_llm_with_retry(cleaned)
    except NLUParseError:
        raise

    validate_parsed_intent(raw_json)
    return ParsedIntent(**raw_json)


@retry(
    retry=retry_if_exception_type(NLUParseError),
    stop=stop_after_attempt(2),
    wait=wait_fixed(1),
    reraise=True,
)
def _call_llm_with_retry(query: str) -> dict:
    """Call Gemini and parse the JSON response. Retried once on failure."""
    settings = get_settings()
    prompt_template: str = settings.prompts_config["parse_query"]
    prompt = prompt_template.format(user_query=query)

    # TODO(Member 3): Replace this stub with a real Gemini call.
    #   Recommended approach:
    #     from langchain_google_genai import ChatGoogleGenerativeAI
    #     llm = ChatGoogleGenerativeAI(
    #         model=settings.gemini_model,
    #         temperature=settings.gemini_temperature,
    #         google_api_key=settings.google_api_key,
    #     )
    #     response = llm.invoke(prompt)
    #     raw_text = response.content
    #   Then parse raw_text as JSON below.
    #
    #   Use response_mime_type="application/json" or structured outputs if
    #   the Gemini SDK version supports it, to reduce parse failures.

    logger.debug("Calling Gemini for NLU parse (query=%r)", query[:60])

    # ── STUB — remove once real LLM call is wired ─────────────────────────────
    raw_text = """{
      "language": "en",
      "origin": null,
      "destination": null,
      "requested_time": null,
      "raw_intent": "STUB — real Gemini call not yet implemented"
    }"""
    # ── END STUB ───────────────────────────────────────────────────────────────

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise NLUParseError(f"LLM returned invalid JSON: {raw_text[:200]}") from exc

    return data
