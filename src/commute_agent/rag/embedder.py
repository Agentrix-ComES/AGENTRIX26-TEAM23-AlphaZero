"""
Text embedder using Google's text-embedding-004 model via LangChain.

Exposed as embed_texts() so the ingest script and retrieval layer share
the same embedding call with no duplication.
"""

from __future__ import annotations

from functools import lru_cache

from commute_agent.core.config import get_settings
from commute_agent.core.exceptions import EmbeddingError
from commute_agent.core.logging import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=1)
def _get_embeddings():
    """Lazy-load the LangChain embedding wrapper (cached after first call)."""
    settings = get_settings()

    # Requires: pip install langchain-google-genai and GOOGLE_API_KEY in .env
    # from langchain_google_genai import GoogleGenerativeAIEmbeddings
    # return GoogleGenerativeAIEmbeddings(model=settings.embedding_model, google_api_key=settings.google_api_key)
    raise EmbeddingError("GoogleGenerativeAIEmbeddings not configured — set GOOGLE_API_KEY in .env")


def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Embed a batch of texts and return their float vectors.

    Raises EmbeddingError on failure so callers can handle gracefully.
    """
    if not texts:
        return []

    logger.debug("Embedding %d text(s)", len(texts))
    embeddings = _get_embeddings()

    try:
        # return embeddings.embed_documents(texts)
        raise NotImplementedError("embed_texts — configure _get_embeddings() first")
    except Exception as exc:
        raise EmbeddingError(f"Embedding call failed: {exc}") from exc
