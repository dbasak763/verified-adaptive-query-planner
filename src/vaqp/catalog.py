from __future__ import annotations

import os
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

    def register(self, source: Source) -> Catalog:
        self._sources[source.strategy] = source
        return self

    def source_for(self, strategy: Strategy) -> Source | None:
        return self._sources.get(strategy)

    @property
    def strategies(self) -> set[Strategy]:
        return set(self._sources)

    @classmethod
    def demo(cls, root: Path) -> Catalog:
        return (
            cls()
            .register(Source("telemetry-sql", Strategy.SQL, "Structured device measurements", {"path": str(root / "demo.db")}))
            .register(Source("network-graph", Strategy.GRAPH, "Device, tower, and region relationships", {"path": str(root / "graph.json")}))
            .register(Source("runbooks", Strategy.VECTOR, "Operational runbooks and incident notes", {"path": str(root / "documents.json")}))
            .register(Source("runbooks-lexical", Strategy.FULL_TEXT, "Exact-term document retrieval", {"path": str(root / "documents.json")}))
            .register(Source("inventory", Strategy.HIERARCHICAL, "Nested device inventory", {"path": str(root / "inventory.xml")}))
            .register(Source("language-model", Strategy.DIRECT, "Answers that need no private data"))
        )

    @classmethod
    def production(cls, root: Path) -> Catalog:
        required = ("VAQP_POSTGRES_DSN", "VAQP_NEO4J_URI", "VAQP_NEO4J_USER", "VAQP_NEO4J_PASSWORD")
        missing = [name for name in required if not os.environ.get(name)]
        if missing:
            raise ValueError(f"missing production configuration: {', '.join(missing)}")
        return (
            cls()
            .register(Source("telemetry-postgres", Strategy.SQL, "PostgreSQL telemetry", {"driver": "postgres", "dsn": os.environ["VAQP_POSTGRES_DSN"]}))
            .register(
                Source(
                    "network-neo4j",
                    Strategy.GRAPH,
                    "Neo4j telemetry graph",
                    {
                        "driver": "neo4j",
                        "uri": os.environ["VAQP_NEO4J_URI"],
                        "user": os.environ["VAQP_NEO4J_USER"],
                        "password": os.environ["VAQP_NEO4J_PASSWORD"],
                        "database": os.environ.get("VAQP_NEO4J_DATABASE", "neo4j"),
                        "seed_path": str(root / "graph.json"),
                    },
                )
            )
            .register(
                Source(
                    "runbooks-neo4j-vector",
                    Strategy.VECTOR,
                    "Neo4j vector-indexed runbooks",
                    {
                        "driver": "neo4j_vector",
                        "uri": os.environ["VAQP_NEO4J_URI"],
                        "user": os.environ["VAQP_NEO4J_USER"],
                        "password": os.environ["VAQP_NEO4J_PASSWORD"],
                        "database": os.environ.get("VAQP_NEO4J_DATABASE", "neo4j"),
                        "path": str(root / "documents.json"),
                    },
                )
            )
            .register(Source("runbooks-lexical", Strategy.FULL_TEXT, "Exact-term retrieval", {"path": str(root / "documents.json")}))
            .register(Source("inventory", Strategy.HIERARCHICAL, "Nested inventory", {"path": str(root / "inventory.xml")}))
            .register(Source("language-model", Strategy.DIRECT, "Direct model response"))
        )
