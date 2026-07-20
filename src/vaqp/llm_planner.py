from __future__ import annotations

import json
import os
from dataclasses import dataclass
from urllib.request import Request, urlopen

from .catalog import Catalog
from .models import PlanStep, QueryPlan, Strategy
from .planner import HeuristicPlanner


@dataclass
class LLMPlanner:
    """Structured planner for OpenAI-compatible chat-completions endpoints."""

    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 20.0
    name: str = "llm-structured-v1"

    @classmethod
    def from_env(cls) -> "LLMPlanner":
        return cls(
            base_url=os.environ["VAQP_LLM_BASE_URL"].rstrip("/"),
            api_key=os.environ["VAQP_LLM_API_KEY"],
            model=os.environ["VAQP_LLM_MODEL"],
        )

    def plan(self, question: str, catalog: Catalog) -> QueryPlan:
        strategies = sorted(strategy.value for strategy in catalog.strategies)
        prompt = {
            "role": "You are a read-only heterogeneous query planner.",
            "available_strategies": strategies,
            "question": question,
            "output_contract": {
                "steps": [{
                    "question": "sub-question", "strategy": "one available strategy",
                    "query": "executable query or retrieval text", "confidence": "0..1",
                    "estimated_cost": "0..1", "rationale": "short reason", "fallback": "strategy or null",
                }]
            },
            "rules": ["Return JSON only.", "SQL must be one read-only SELECT or WITH query.", "Prefer direct when retrieval is unnecessary."],
        }
        payload = json.dumps({
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": json.dumps(prompt)}],
        }).encode()
        request = Request(
            f"{self.base_url}/chat/completions", data=payload,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=self.timeout_seconds) as response:
            content = json.loads(response.read())["choices"][0]["message"]["content"]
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
            id=f"step-{index}", question=str(item["question"]), strategy=strategy,
            query=str(item["query"]), confidence=confidence, estimated_cost=cost,
            rationale=str(item["rationale"]), fallback=fallback,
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
        except Exception:
            plan = self.fallback.plan(question, catalog)
            return QueryPlan(plan.question, plan.steps, planner=f"{plan.planner}:llm-fallback")
