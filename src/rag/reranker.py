"""Reranking module for retrieved documents."""

from __future__ import annotations

import re
from typing import List


def _tokenize(text: str) -> set[str]:
    return set(token for token in re.findall(r"\w+", text.lower()) if len(token) > 2)


class Reranker:
    """Rerank retrieved guideline snippets by relevance."""

    def rerank(self, query: str, documents: List[dict], top_k: int = 5) -> List[dict]:
        if top_k <= 0:
            return []
        if not documents:
            return []

        query_tokens = _tokenize(query)
        scored: list[dict] = []

        for document in documents:
            doc_text = document.get("text", "")
            doc_tokens = _tokenize(doc_text)
            overlap = len(query_tokens.intersection(doc_tokens))
            base_score = document.get("score")
            lexical_score = overlap / max(len(query_tokens), 1)
            final_score = lexical_score if base_score is None else (0.7 * float(base_score) + 0.3 * lexical_score)

            enriched = dict(document)
            enriched["score"] = final_score
            scored.append(enriched)

        scored.sort(key=lambda item: item.get("score", 0), reverse=True)
        return scored[:top_k]
