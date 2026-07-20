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


class DocumentConnector:
    def __init__(self, semantic: bool = True, top_k: int = 3) -> None:
        self.semantic = semantic
        self.top_k = top_k

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        documents = json.loads(Path(source.config["path"]).read_text())
        query_terms = Counter(tokens(query))
        scored = []
        for document in documents:
            body_terms = Counter(tokens(document["title"] + " " + document["body"]))
            overlap = sum(min(count, body_terms[term]) for term, count in query_terms.items())
            norm = math.sqrt(sum(v * v for v in body_terms.values())) or 1
            semantic_bonus = 0.2 if self.semantic and ({"degradation", "signal", "quality"} & set(query_terms)) & ({"degradation", "signal", "quality"} & set(body_terms)) else 0
            score = overlap / norm + semantic_bonus
            if score > 0:
                scored.append((score, document))
        scored.sort(key=lambda item: item[0], reverse=True)
        evidence = [Evidence(source=source.name, locator=doc["id"], content=doc["body"], score=round(score, 4), metadata={"title": doc["title"]}) for score, doc in scored[: self.top_k]]
        return [dict(locator=item.locator, title=item.metadata["title"], score=item.score, content=item.content) for item in evidence], evidence

