import json
from pathlib import Path

from vaqp.catalog import Catalog
from vaqp.demo import prepare
from vaqp.engine import QueryEngine
from vaqp.models import Strategy


def build_engine(tmp_path: Path) -> QueryEngine:
    prepare(tmp_path)
    return QueryEngine(Catalog.demo(tmp_path))


def test_sql_is_executed_and_verified(tmp_path):
    response = build_engine(tmp_path).query("What is the average faithfulness score by model family?")
    assert response.verification.passed
    assert response.results[0].step.strategy == Strategy.SQL
    assert response.results[0].answer[0]["model_family"] == "router-medium"
    assert "[evaluations-sql:row:1]" in response.answer


def test_graph_result_has_provenance(tmp_path):
    response = build_engine(tmp_path).query("Which model was produced by pipeline-rag-eval?")
    assert response.verification.passed
    assert any("pipeline-rag-eval" in evidence.content for evidence in response.results[0].evidence)


def test_hierarchical_query_filters_runtime(tmp_path):
    response = build_engine(tmp_path).query("Which registry artifacts use runtime python311?")
    assert response.verification.passed
    assert len(response.results[0].answer) == 2


def test_response_serializes(tmp_path):
    response = build_engine(tmp_path).query("Find the guide for low grounding recovery")
    assert json.dumps(response.to_dict())


def test_direct_answer_is_real_and_has_provenance(tmp_path):
    response = build_engine(tmp_path).query("What does a query planner do?")
    assert response.verification.passed
    assert "execution strategy" in response.results[0].answer["answer"]
    assert response.results[0].evidence[0].metadata["provider"] == "offline-baseline"


def test_empty_question_is_rejected(tmp_path):
    import pytest

    with pytest.raises(ValueError, match="must not be empty"):
        build_engine(tmp_path).query("  ")


def test_empty_primary_route_is_repaired(tmp_path):
    engine = build_engine(tmp_path)

    class EmptyConnector:
        def execute(self, query, question, source):
            return [], []

    engine.connectors[Strategy.VECTOR] = EmptyConnector()
    response = engine.query("Find the guide for low grounding recovery")
    assert response.verification.passed
    assert response.results[0].repaired
    assert response.results[0].step.strategy == Strategy.FULL_TEXT


def test_readiness_reports_missing_source_file(tmp_path):
    engine = build_engine(tmp_path)
    (tmp_path / "graph.json").unlink()
    readiness = engine.readiness()
    assert readiness["ready"] is False
    assert "graph: source file does not exist" in readiness["issues"]
