"""Guideline retrieval module."""

from __future__ import annotations

from typing import List

from config.settings import get_settings
from src.database.vector_store import VectorStore


class GuidelineRetriever:
    """Retrieve relevant guideline fragments for a query."""

    def __init__(self, vector_store: VectorStore | None = None, collection_name: str = "clinical_guidelines"):
        settings = get_settings()
        self.vector_store = vector_store or VectorStore(settings.chroma_persist_directory)
        self.collection_name = collection_name
        self.vector_store.create_collection(collection_name)

    def retrieve(self, query: str, filters: dict | None = None, top_k: int = 5) -> List[dict]:
        if filters:
            filtered_docs = self.vector_store.search_by_metadata(filters)
            if not filtered_docs:
                return []
            # Keep filtered subset small and then rerank by query similarity through semantic search fallback.
            # For MVP we return filtered subset capped by top_k.
            return filtered_docs[:top_k]

        return self.vector_store.search(query=query, top_k=top_k)
