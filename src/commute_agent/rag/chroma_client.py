"""
Singleton Chroma client — creates or opens the persisted collection.

All RAG modules import `get_collection()` instead of constructing their own client,
so the persist directory is only opened once per process.
"""

from __future__ import annotations

from functools import lru_cache

import chromadb
from chromadb import Collection

from commute_agent.core.config import get_settings
from commute_agent.core.logging import get_logger

logger = get_logger(__name__)

COLLECTION_NAME = "sri_lanka_railways_routes"


@lru_cache(maxsize=1)
def get_chroma_client() -> chromadb.PersistentClient:
    settings = get_settings()
    path = str(settings.chroma_persist_dir)
    logger.info("Opening Chroma at %s", path)

    # TODO(Member 1): Confirm chroma_persist_dir exists before opening.
    #   Run `scripts/ingest_timetables.py` first if the db is empty.
    return chromadb.PersistentClient(path=path)


@lru_cache(maxsize=1)
def get_collection() -> Collection:
    client = get_chroma_client()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
