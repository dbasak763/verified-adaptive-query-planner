from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class Strategy(StrEnum):
    SQL = "sql"
    GRAPH = "graph"
    VECTOR = "vector"
    FULL_TEXT = "full_text"
    HIERARCHICAL = "hierarchical"
    DIRECT = "direct"


@dataclass(frozen=True)
class Evidence:
    source: str
    locator: str
    content: str
    score: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PlanStep:
    id: str
    question: str
    strategy: Strategy
    query: str
    confidence: float
    estimated_cost: float
    rationale: str
    fallback: Strategy | None = None


@dataclass(frozen=True)
class QueryPlan:
    question: str
    steps: tuple[PlanStep, ...]
    planner: str = "heuristic"


@dataclass
class StepResult:
    step: PlanStep
    answer: Any = None
    evidence: list[Evidence] = field(default_factory=list)
    latency_ms: float = 0.0
    error: str | None = None
    repaired: bool = False


@dataclass(frozen=True)
class VerificationReport:
    passed: bool
    evidence_coverage: float
    checks: dict[str, bool]
    failures: tuple[str, ...] = ()


@dataclass
class QueryResponse:
    answer: str
    plan: QueryPlan
    results: list[StepResult]
    verification: VerificationReport
    total_latency_ms: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

