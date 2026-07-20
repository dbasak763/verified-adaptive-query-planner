from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .models import Strategy


@dataclass(frozen=True)
class Source:
    name: str
    strategy: Strategy
    description: str
    config: dict[str, Any] = field(default_factory=dict)


class Catalog:
    def __init__(self) -> None:
        self._sources: dict[Strategy, Source] = {}

    def register(self, source: Source) -> "Catalog":
        self._sources[source.strategy] = source
        return self

    def source_for(self, strategy: Strategy) -> Source | None:
        return self._sources.get(strategy)

    @property
    def strategies(self) -> set[Strategy]:
        return set(self._sources)

    @classmethod
    def demo(cls, root: Path) -> "Catalog":
        return (
            cls()
            .register(Source("telemetry-sql", Strategy.SQL, "Structured device measurements", {"path": str(root / "demo.db")}))
            .register(Source("network-graph", Strategy.GRAPH, "Device, tower, and region relationships", {"path": str(root / "graph.json")}))
            .register(Source("runbooks", Strategy.VECTOR, "Operational runbooks and incident notes", {"path": str(root / "documents.json")}))
            .register(Source("runbooks-lexical", Strategy.FULL_TEXT, "Exact-term document retrieval", {"path": str(root / "documents.json")}))
            .register(Source("inventory", Strategy.HIERARCHICAL, "Nested device inventory", {"path": str(root / "inventory.xml")}))
            .register(Source("language-model", Strategy.DIRECT, "Answers that need no private data"))
        )

