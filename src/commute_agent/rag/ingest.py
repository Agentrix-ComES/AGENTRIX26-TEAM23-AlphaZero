"""
One-off ingestion script — run once (or whenever timetable data changes).

Pipeline:
  routes.json → natural-language descriptions → embeddings → Chroma

Usage:
  uv run python -m commute_agent.rag.ingest
  # or via project script:
  uv run ingest
"""

from __future__ import annotations

import json

from commute_agent.core.config import get_settings
from commute_agent.core.logging import get_logger, setup_logging
from commute_agent.domain.models import RouteOption
from commute_agent.rag.chroma_client import get_collection
from commute_agent.rag.embedder import embed_texts

logger = get_logger(__name__)


def ingest_routes() -> int:
    """
    Load routes.json, embed each route's description, and upsert into Chroma.

    Returns the number of documents ingested.
    """
    settings = get_settings()
    collection = get_collection()

    with open(settings.routes_path, encoding="utf-8") as f:
        raw_routes: list[dict] = json.load(f)

    routes = [RouteOption(**r) for r in raw_routes]
    logger.info("Loaded %d routes from %s", len(routes), settings.routes_path)

    # TODO(Member 1): If the PDF extraction path is used, load from parsed output
    #   instead of routes.json here (same downstream interface).

    ids = [r.train_id for r in routes]
    texts = [r.description for r in routes]
    metadatas = [
        {
            "train_id": r.train_id,
            "line": r.line,
            "origin": r.origin,
            "destination": r.destination,
            "departure_time": r.departure_time,
            "arrival_time": r.arrival_time,
        }
        for r in routes
    ]

    logger.info("Embedding %d route descriptions…", len(texts))
    vectors = embed_texts(texts)

    collection.upsert(ids=ids, embeddings=vectors, documents=texts, metadatas=metadatas)
    logger.info("Upserted %d documents into Chroma collection", len(ids))
    return len(ids)


def main() -> None:
    setup_logging()

    # TODO(Member 1): Optionally attempt pdfplumber extraction first:
    #   from commute_agent.scripts.ingest_timetables import extract_from_pdfs
    #   extract_from_pdfs()   # writes/updates routes.json
    # Then fall through to ingest_routes() regardless.

    count = ingest_routes()
    logger.info("Ingestion complete: %d routes indexed.", count)


if __name__ == "__main__":
    main()
