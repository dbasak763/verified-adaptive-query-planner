from __future__ import annotations

import re
from dataclasses import replace

from .catalog import Catalog
from .models import PlanStep, QueryPlan, Strategy


class HeuristicPlanner:
    """Auditable baseline router used for evaluation and offline operation."""

    name = "heuristic-v1"
    _signals: dict[Strategy, tuple[str, ...]] = {
        Strategy.SQL: ("average", "count", "how many", "highest", "lowest", "latency", "measurement", "metric"),
        Strategy.GRAPH: ("connected", "path", "neighbor", "depends", "tower", "region", "relationship", "caused"),
        Strategy.VECTOR: ("similar", "explain", "incident", "runbook", "remediation", "why"),
        Strategy.FULL_TEXT: ("exact", "error code", "message", "contains", "containing", "phrase"),
        Strategy.HIERARCHICAL: ("xml", "json", "nested", "inventory", "firmware", "model"),
    }

    def plan(self, question: str, catalog: Catalog) -> QueryPlan:
        parts = [part.strip() for part in re.split(r"\s+(?:and then|then|and)\s+", question, flags=re.I) if part.strip()]
        if not parts:
            raise ValueError("question must not be empty")
        steps = tuple(self._route(part, index, catalog) for index, part in enumerate(parts, 1))
        return QueryPlan(question=question, steps=steps, planner=self.name)

    def _route(self, question: str, index: int, catalog: Catalog) -> PlanStep:
        lowered = question.lower()
        scores = {strategy: sum(signal in lowered for signal in signals) for strategy, signals in self._signals.items()}
        available = {strategy: score for strategy, score in scores.items() if strategy in catalog.strategies}
        strategy, score = max(available.items(), key=lambda item: (item[1], -list(Strategy).index(item[0])), default=(Strategy.DIRECT, 0))
        if score == 0:
            strategy = Strategy.DIRECT
        confidence = min(0.95, 0.52 + score * 0.13)
        fallback = self._fallback(strategy, catalog)
        return PlanStep(
            id=f"step-{index}",
            question=question,
            strategy=strategy,
            query=self._compile(question, strategy),
            confidence=confidence,
            estimated_cost=self._cost(strategy),
            rationale=f"matched {score} routing signal(s) for {strategy.value}",
            fallback=fallback,
        )

    @staticmethod
    def _compile(question: str, strategy: Strategy) -> str:
        lowered = question.lower()
        if strategy == Strategy.SQL:
            if "average" in lowered and "signal" in lowered:
                return "SELECT region, ROUND(AVG(signal_quality), 2) AS avg_signal_quality FROM telemetry GROUP BY region ORDER BY avg_signal_quality"
            if "count" in lowered or "how many" in lowered:
                return "SELECT region, COUNT(*) AS measurement_count FROM telemetry GROUP BY region ORDER BY region"
            return "SELECT device_id, region, signal_quality, latency_ms FROM telemetry ORDER BY recorded_at DESC LIMIT 10"
        if strategy == Strategy.GRAPH:
            return question
        if strategy in (Strategy.VECTOR, Strategy.FULL_TEXT):
            return question
        if strategy == Strategy.HIERARCHICAL:
            model = re.search(r"model\s+([\w-]+)", question, re.I)
            return f".//device[model='{model.group(1)}']" if model else ".//device"
        return question

    @staticmethod
    def _cost(strategy: Strategy) -> float:
        return {Strategy.DIRECT: 0.05, Strategy.FULL_TEXT: 0.15, Strategy.SQL: 0.25, Strategy.HIERARCHICAL: 0.3, Strategy.VECTOR: 0.55, Strategy.GRAPH: 0.7}[strategy]

    @staticmethod
    def _fallback(strategy: Strategy, catalog: Catalog) -> Strategy | None:
        candidate = {
            Strategy.VECTOR: Strategy.FULL_TEXT,
            Strategy.GRAPH: Strategy.SQL,
            Strategy.SQL: Strategy.FULL_TEXT,
            Strategy.HIERARCHICAL: Strategy.FULL_TEXT,
        }.get(strategy)
        return candidate if candidate in catalog.strategies else None

    @staticmethod
    def with_strategy(step: PlanStep, strategy: Strategy) -> PlanStep:
        return replace(step, strategy=strategy, query=step.question, confidence=max(0.3, step.confidence - 0.2), fallback=None)
