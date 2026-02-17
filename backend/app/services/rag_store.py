from __future__ import annotations

from functools import lru_cache

from langchain_postgres import PGVector

from app.core.config import get_settings
from app.services.vector_service import get_embeddings


@lru_cache
def get_vectorstore() -> PGVector:
    """Vector store for uploaded documents (RAG)."""
    settings = get_settings()
    embeddings = get_embeddings()
    return PGVector(
        embeddings=embeddings,
        collection_name="documents",
        connection=settings.database_url,
        use_jsonb=True,
    )


@lru_cache
def get_memory_store() -> PGVector:
    """Vector store for long-term user memory."""
    settings = get_settings()
    embeddings = get_embeddings()
    return PGVector(
        embeddings=embeddings,
        collection_name="memory",
        connection=settings.database_url,
        use_jsonb=True,
    )


@lru_cache
def get_conversation_store() -> PGVector:
    """Vector store for conversation history search."""
    settings = get_settings()
    embeddings = get_embeddings()
    return PGVector(
        embeddings=embeddings,
        collection_name="conversations",
        connection=settings.database_url,
        use_jsonb=True,
    )
