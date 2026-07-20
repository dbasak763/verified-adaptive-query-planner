from __future__ import annotations

import json
from time import perf_counter

from .catalog import Catalog
from .connectors import DirectConnector, DocumentConnector, GraphConnector, HierarchicalConnector, SQLiteConnector, XQueryJarConnector
from .metrics import METRICS
from .models import QueryResponse, StepResult, Strategy
from .planner import HeuristicPlanner
from .verifier import Verifier


class QueryEngine:
    def __init__(self, catalog: Catalog, planner=None, verifier=None) -> None:
        self.catalog = catalog
        self.planner = planner or HeuristicPlanner()
        self.verifier = verifier or Verifier()
        self.connectors = {
            Strategy.SQL: SQLiteConnector(),
            Strategy.GRAPH: GraphConnector(),
            Strategy.VECTOR: DocumentConnector(semantic=True),
            Strategy.FULL_TEXT: DocumentConnector(semantic=False),
            Strategy.HIERARCHICAL: XQueryJarConnector() if (catalog.source_for(Strategy.HIERARCHICAL) and catalog.source_for(Strategy.HIERARCHICAL).config.get("jar")) else HierarchicalConnector(),
            Strategy.DIRECT: DirectConnector(),
        }

    def query(self, question: str) -> QueryResponse:
        started = perf_counter()
        plan = self.planner.plan(question.strip(), self.catalog)
        results = [self._execute_with_repair(step) for step in plan.steps]
        verification = self.verifier.verify(plan, results)
        answer = self._assemble(results, verification.passed)
        response = QueryResponse(answer, plan, results, verification, (perf_counter() - started) * 1000)
        METRICS.observe(response)
        return response

    def _execute_with_repair(self, step) -> StepResult:
        result = self._execute(step)
        if (result.error or result.answer in (None, [], "")) and step.fallback:
            repaired_step = HeuristicPlanner.with_strategy(step, step.fallback)
            repaired = self._execute(repaired_step)
            repaired.repaired = True
            return repaired
        return result

    def _execute(self, step) -> StepResult:
        started = perf_counter()
        source = self.catalog.source_for(step.strategy)
        try:
            if source is None:
                raise LookupError(f"no source registered for {step.strategy.value}")
            answer, evidence = self.connectors[step.strategy].execute(step.query, step.question, source)
            return StepResult(step=step, answer=answer, evidence=evidence, latency_ms=(perf_counter() - started) * 1000)
        except Exception as exc:
            return StepResult(step=step, error=f"{type(exc).__name__}: {exc}", latency_ms=(perf_counter() - started) * 1000)

    @staticmethod
    def _assemble(results: list[StepResult], verified: bool) -> str:
        sections = []
        for result in results:
            label = f"[{result.step.strategy.value}]"
            value = result.answer if result.error is None else {"error": result.error}
            sections.append(f"{label} {json.dumps(value, sort_keys=True)}")
        status = "verified" if verified else "unverified"
        return f"{status}: " + " | ".join(sections)
