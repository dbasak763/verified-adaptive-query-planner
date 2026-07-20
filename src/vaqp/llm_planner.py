from __future__ import annotations

import json
from dataclasses import dataclass

from .catalog import Catalog
from .models import PlanStep, QueryPlan, Strategy
from .planner import HeuristicPlanner
from .providers import ChatCompletionsClient, ProviderError


@dataclass
class LLMPlanner:
    """Structured planner for OpenAI-compatible chat-completions endpoints."""

    client: ChatCompletionsClient
    name: str = "llm-structured-v1"

    @classmethod
    def from_env(cls) -> LLMPlanner:
        return cls(ChatCompletionsClient.from_env())

    def plan(self, question: str, catalog: Catalog) -> QueryPlan:
        strategies = sorted(strategy.value for strategy in catalog.strategies)
        prompt = {
            "role": "You are a read-only heterogeneous query planner.",
            "available_strategies": strategies,
            "question": question,
            "output_contract": {
                "steps": [
                    {
                        "question": "sub-question",
                        "strategy": "one available strategy",
                        "query": "executable query or retrieval text",
                        "confidence": "0..1",
                        "estimated_cost": "0..1",
                        "rationale": "short reason",
                        "fallback": "strategy or null",
                    }
                ]
            },
            "rules": ["Return JSON only.", "SQL must be one read-only SELECT or WITH query.", "Prefer direct when retrieval is unnecessary."],
        }
        content = self.client.complete([{"role": "user", "content": json.dumps(prompt)}], json_mode=True)
        data = json.loads(content)
        steps = tuple(self._step(item, index, catalog) for index, item in enumerate(data["steps"], 1))
        if not steps:
            raise ValueError("LLM returned an empty plan")
        return QueryPlan(question, steps, planner=self.name)

    @staticmethod
    def _step(item: dict, index: int, catalog: Catalog) -> PlanStep:
        strategy = Strategy(item["strategy"])
        if strategy not in catalog.strategies:
            raise ValueError(f"unavailable strategy: {strategy}")
        fallback = Strategy(item["fallback"]) if item.get("fallback") else None
        if fallback not in catalog.strategies:
            fallback = None
        confidence = float(item["confidence"])
        cost = float(item["estimated_cost"])
        if not 0 <= confidence <= 1 or not 0 <= cost <= 1:
            raise ValueError("confidence and cost must be in [0, 1]")
        return PlanStep(
            id=f"step-{index}",
            question=str(item["question"]),
            strategy=strategy,
            query=str(item["query"]),
            confidence=confidence,
            estimated_cost=cost,
            rationale=str(item["rationale"]),
            fallback=fallback,
        )


class ResilientPlanner:
    """Uses an LLM when configured and falls back to the auditable baseline."""

    name = "resilient-llm"

    def __init__(self, primary: LLMPlanner, fallback: HeuristicPlanner | None = None) -> None:
        self.primary = primary
        self.fallback = fallback or HeuristicPlanner()

    def plan(self, question: str, catalog: Catalog) -> QueryPlan:
        try:
            return self.primary.plan(question, catalog)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError, OSError, ProviderError):
            plan = self.fallback.plan(question, catalog)
            return QueryPlan(plan.question, plan.steps, planner=f"{plan.planner}:llm-fallback")
