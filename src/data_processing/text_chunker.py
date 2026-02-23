"""Text chunking utilities."""

from __future__ import annotations

import re
from typing import List


def _split_sentences(text: str) -> list[str]:
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []
    parts = re.split(r"(?<=[.!?])\s+", normalized)
    return [part.strip() for part in parts if part.strip()]


def chunk_document(text: str, chunk_size: int, overlap: int) -> List[str]:
    """Split text into chunks preserving sentence boundaries when possible."""

    if chunk_size <= 0:
        raise ValueError("chunk_size must be > 0")
    if overlap < 0:
        raise ValueError("overlap must be >= 0")
    if overlap >= chunk_size:
        raise ValueError("overlap must be < chunk_size")

    sentences = _split_sentences(text)
    if not sentences:
        return []

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for sentence in sentences:
        sentence_len = len(sentence)
        separator = 1 if current else 0
        if current and current_len + separator + sentence_len > chunk_size:
            chunk_text = " ".join(current).strip()
            chunks.append(chunk_text)

            if overlap > 0 and chunk_text:
                overlap_text = chunk_text[-overlap:]
                current = [overlap_text]
                current_len = len(overlap_text)
            else:
                current = []
                current_len = 0

        separator = 1 if current else 0
        current.append(sentence)
        current_len += separator + sentence_len

    if current:
        chunks.append(" ".join(current).strip())

    return chunks
