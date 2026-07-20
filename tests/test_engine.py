import json
from pathlib import Path

from vaqp.catalog import Catalog
from vaqp.demo import initialize
from vaqp.engine import QueryEngine
from vaqp.models import Strategy


def build_engine(tmp_path: Path) -> QueryEngine:
    examples = Path(__file__).resolve().parents[1] / "examples"
    for name in ("documents.json", "graph.json", "inventory.xml"):
        (tmp_path / name).write_text((examples / name).read_text())
    initialize(tmp_path)
    return QueryEngine(Catalog.demo(tmp_path))


def test_sql_is_executed_and_verified(tmp_path):
    response = build_engine(tmp_path).query("What is the average signal quality by region?")
    assert response.verification.passed
    assert response.results[0].step.strategy == Strategy.SQL
    assert response.results[0].answer[0]["region"] == "west"


def test_graph_result_has_provenance(tmp_path):
    response = build_engine(tmp_path).query("Which devices are connected to tower-7?")
    assert response.verification.passed
    assert any("tower-7" in evidence.content for evidence in response.results[0].evidence)


def test_hierarchical_query_filters_model(tmp_path):
    response = build_engine(tmp_path).query("Which inventory devices use model XR5?")
    assert response.verification.passed
    assert len(response.results[0].answer) == 2


def test_response_serializes(tmp_path):
    response = build_engine(tmp_path).query("Find the runbook for signal degradation")
    assert json.dumps(response.to_dict())

