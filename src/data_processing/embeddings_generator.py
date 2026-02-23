"""Embeddings generation utilities."""

from __future__ import annotations

import hashlib
from typing import Dict, List


class EmbeddingsGenerator:
    """Generate vector embeddings for text chunks.

    Tries to use SentenceTransformers model. If unavailable in runtime,
    falls back to deterministic hash-based vectors to keep pipeline testable.
    """

    def __init__(self, model_name: str = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"):
        self.model_name = model_name
        self._cache: Dict[str, List[float]] = {}
        self._model = None
        self._fallback_dim = 32

        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(model_name)
        except Exception:
            self._model = None

    def _fallback_embedding(self, text: str) -> List[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        values = [byte / 255.0 for byte in digest]
        return values[: self._fallback_dim]

    def _encode_batch(self, texts: List[str]) -> List[List[float]]:
        if self._model is None:
            return [self._fallback_embedding(text) for text in texts]

        vectors = self._model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
        return [vector.tolist() for vector in vectors]

    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings with memoization for repeated inputs."""

        if not texts:
            return []

        normalized_texts = [text.strip() for text in texts]
        missing = [text for text in normalized_texts if text not in self._cache]
        if missing:
            encoded = self._encode_batch(missing)
            for text, vector in zip(missing, encoded, strict=False):
                self._cache[text] = vector

        return [self._cache[text] for text in normalized_texts]
