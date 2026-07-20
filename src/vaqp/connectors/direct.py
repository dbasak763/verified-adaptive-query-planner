from __future__ import annotations

from ..catalog import Source
from ..models import Evidence
from ..providers import ChatCompletionsClient


class DirectConnector:
    """Answers directly with a provider or a deterministic offline knowledge base."""

    _answers = {
        "query planner": ("A query planner converts a declarative request into an execution strategy, estimates alternative costs, and selects a plan that preserves the request's semantics."),
        "retrieval augmented generation": ("Retrieval-augmented generation grounds a generated response in evidence retrieved from an external corpus."),
        "rag": "RAG retrieves relevant evidence before generating an answer so the response can be grounded in source material.",
    }

    def __init__(self, client: ChatCompletionsClient | None = None) -> None:
        self.client = client

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        if self.client:
            answer = self.client.complete(
                [
                    {"role": "system", "content": "Answer concisely. This route has no private retrieval context; do not invent citations."},
                    {"role": "user", "content": question},
                ]
            )
            provider = self.client.model
        else:
            lowered = question.lower()
            answer = next((value for key, value in self._answers.items() if key in lowered), None)
            if answer is None:
                answer = "No registered private-data source is needed, but a model provider is required for an open-domain answer."
            provider = "offline-baseline"
        evidence = [Evidence(source=source.name, locator=f"direct:{provider}", content=answer, metadata={"provider": provider})]
        return {"answer": answer, "provider": provider}, evidence
