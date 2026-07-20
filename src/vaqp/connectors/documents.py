from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

from ..catalog import Source
from ..models import Evidence


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_-]+", text.lower())


class HashingEmbedder:
    """Deterministic local feature embeddings for reproducible vector retrieval."""

    _concepts = {
        "grounding": "grounding grounded groundedness citation citations evidence support",
        "degradation": "degradation deteriorate deterioration poor worse decline low",
        "remediation": "remediation repair fix resolve restore recovery mitigation rollback",
        "evaluation": "evaluation benchmark score quality assessment",
        "cost": "cost budget spend expensive token",
    }

    def __init__(self, dimensions: int = 384) -> None:
        self.dimensions = dimensions

    def embed(self, text: str) -> list[float]:
        expanded = text.lower()
        for canonical, related in self._concepts.items():
            if any(term in expanded for term in related.split()):
                expanded += " " + canonical
        features = tokens(expanded)
        features += [f"c3:{expanded[i : i + 3]}" for i in range(max(0, len(expanded) - 2))]
        vector = [0.0] * self.dimensions
        for feature in features:
            encoded = feature.encode()
            index = sum((position + 1) * byte for position, byte in enumerate(encoded)) % self.dimensions
            sign = -1.0 if sum(encoded) % 2 else 1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    @staticmethod
    def similarity(left: list[float], right: list[float]) -> float:
        return sum(a * b for a, b in zip(left, right, strict=True))


class DocumentConnector:
    def __init__(self, semantic: bool = True, top_k: int = 3, embedder: HashingEmbedder | None = None) -> None:
        self.semantic = semantic
        self.top_k = top_k
        self.embedder = embedder or HashingEmbedder()

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        documents = json.loads(Path(source.config["path"]).read_text())
        query_terms = Counter(tokens(query))
        query_vector = self.embedder.embed(query) if self.semantic else []
        scored = []
        for document in documents:
            text = document["title"] + " " + document["body"]
            body_terms = Counter(tokens(text))
            overlap = sum(min(count, body_terms[term]) for term, count in query_terms.items())
            norm = math.sqrt(sum(v * v for v in body_terms.values())) or 1
            lexical_score = overlap / norm
            vector_score = self.embedder.similarity(query_vector, self.embedder.embed(text)) if self.semantic else 0.0
            score = (0.25 * lexical_score + 0.75 * max(0.0, vector_score)) if self.semantic else lexical_score
            if score > 0:
                scored.append((score, document))
        scored.sort(key=lambda item: item[0], reverse=True)
        evidence = [Evidence(source=source.name, locator=doc["id"], content=doc["body"], score=round(score, 4), metadata={"title": doc["title"]}) for score, doc in scored[: self.top_k]]
        return [dict(locator=item.locator, title=item.metadata["title"], score=item.score, content=item.content) for item in evidence], evidence
