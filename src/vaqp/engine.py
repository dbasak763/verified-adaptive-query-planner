from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path
from time import perf_counter

from .catalog import Catalog
from .connectors import DirectConnector, DocumentConnector, GraphConnector, HierarchicalConnector, Neo4jConnector, Neo4jVectorConnector, PostgresConnector, SQLiteConnector, XQueryJarConnector
from .metrics import METRICS
from .models import QueryResponse, StepResult, Strategy
from .planner import HeuristicPlanner
from .synthesizer import GroundedSynthesizer
from .verifier import Verifier


class QueryEngine:
    def __init__(self, catalog: Catalog, planner=None, verifier=None, direct_client=None, connectors=None, synthesizer=None) -> None:
        self.catalog = catalog
        self.planner = planner or HeuristicPlanner()
        self.verifier = verifier or Verifier()
        self.synthesizer = synthesizer or GroundedSynthesizer()
        sql_source = catalog.source_for(Strategy.SQL)
        graph_source = catalog.source_for(Strategy.GRAPH)
        vector_source = catalog.source_for(Strategy.VECTOR)
        self.connectors = connectors or {
            Strategy.SQL: PostgresConnector() if sql_source and sql_source.config.get("driver") == "postgres" else SQLiteConnector(),
            Strategy.GRAPH: Neo4jConnector() if graph_source and graph_source.config.get("driver") == "neo4j" else GraphConnector(),
            Strategy.VECTOR: Neo4jVectorConnector() if vector_source and vector_source.config.get("driver") == "neo4j_vector" else DocumentConnector(semantic=True),
            Strategy.FULL_TEXT: DocumentConnector(semantic=False),
            Strategy.HIERARCHICAL: XQueryJarConnector() if (catalog.source_for(Strategy.HIERARCHICAL) and catalog.source_for(Strategy.HIERARCHICAL).config.get("jar")) else HierarchicalConnector(),
            Strategy.DIRECT: DirectConnector(direct_client),
        }

    def query(self, question: str) -> QueryResponse:
        started = perf_counter()
        normalized = question.strip()
        if not normalized:
            raise ValueError("question must not be empty")
        if len(normalized) > 4000:
            raise ValueError("question exceeds 4000 characters")
        plan = self.planner.plan(normalized, self.catalog)
        results = [self._execute_with_repair(step) for step in plan.steps]
        verification = self.verifier.verify(plan, results)
        answer = self.synthesizer.synthesize(results, verification.passed)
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

    def capabilities(self) -> dict:
        return {
            "planner": getattr(self.planner, "name", type(self.planner).__name__),
            "strategies": {
                strategy.value: {
                    "source": self.catalog.source_for(strategy).name if self.catalog.source_for(strategy) else None,
                    "connector": type(connector).__name__,
                }
                for strategy, connector in self.connectors.items()
            },
        }

    def readiness(self) -> dict:
        issues = []
        for strategy in Strategy:
            source = self.catalog.source_for(strategy)
            if source is None:
                issues.append(f"{strategy.value}: no source registered")
                continue
            path = source.config.get("path")
            if path and not Path(path).is_file():
                issues.append(f"{strategy.value}: source file does not exist")
            if source.config.get("driver") == "postgres" and importlib.util.find_spec("psycopg") is None:
                issues.append("sql: production dependency 'psycopg' is unavailable")
            if source.config.get("driver") in {"neo4j", "neo4j_vector"} and importlib.util.find_spec("neo4j") is None:
                issues.append("graph: production dependency 'neo4j' is unavailable")
            if source.config.get("jar") and shutil.which("java") is None:
                issues.append("hierarchical: Java runtime is unavailable")
        return {"ready": not issues, "issues": issues, "capabilities": self.capabilities()}
