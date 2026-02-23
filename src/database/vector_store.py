"""Vector store abstraction."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, List

import chromadb

from src.data_processing.embeddings_generator import EmbeddingsGenerator


class VectorStore:
    """Wrapper around vector database operations."""

    def __init__(self, persist_directory: str):
        self.persist_directory = persist_directory
        Path(self.persist_directory).mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=self.persist_directory)
        self.collection = None
        self.collection_name: str | None = None
        self.embeddings_generator: EmbeddingsGenerator | None = None

    def _get_embedder(self) -> EmbeddingsGenerator:
        if self.embeddings_generator is None:
            self.embeddings_generator = EmbeddingsGenerator()
        return self.embeddings_generator

    def create_collection(self, name: str):
        self.collection_name = name
        self.collection = self.client.get_or_create_collection(name=name)
        return self.collection

    def add_documents(self, documents: List[str], embeddings: List[List[float]], metadatas: List[dict]) -> bool:
        if self.collection is None:
            raise RuntimeError("Collection is not initialized. Call create_collection first.")

        if not (len(documents) == len(embeddings) == len(metadatas)):
            raise ValueError("documents, embeddings and metadatas must have equal length")

        if not documents:
            return True

        ids = [str(uuid.uuid4()) for _ in documents]
        self.collection.add(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        return True

    def search(self, query: str, top_k: int) -> List[dict[str, Any]]:
        if self.collection is None:
            raise RuntimeError("Collection is not initialized. Call create_collection first.")

        if top_k <= 0:
            return []

        query_embedding = self._get_embedder().generate_embeddings([query])[0]
        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )

        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]

        items: list[dict[str, Any]] = []
        for index, text in enumerate(documents):
            metadata = metadatas[index] if index < len(metadatas) else {}
            distance = distances[index] if index < len(distances) else None
            if distance is None:
                score = None
            else:
                # Chroma distance is lower-is-better and can be > 1.0.
                # Normalize to 0..1 similarity to avoid negative "scores".
                score = 1.0 / (1.0 + max(float(distance), 0.0))
            items.append(
                {
                    "text": text,
                    "metadata": metadata,
                    "score": score,
                }
            )
        return items

    def search_by_metadata(self, filters: dict) -> List[dict[str, Any]]:
        if self.collection is None:
            raise RuntimeError("Collection is not initialized. Call create_collection first.")

        result = self.collection.get(where=filters, include=["metadatas", "documents"])
        documents = result.get("documents", [])
        metadatas = result.get("metadatas", [])

        items: list[dict[str, Any]] = []
        for index, text in enumerate(documents):
            metadata = metadatas[index] if index < len(metadatas) else {}
            items.append({"text": text, "metadata": metadata})
        return items
