from vaqp.catalog import Source
from vaqp.connectors.documents import DocumentConnector
from vaqp.connectors.graph import GraphConnector
from vaqp.demo import prepare
from vaqp.models import Strategy


def test_vector_retrieval_matches_semantic_paraphrase(tmp_path):
    prepare(tmp_path)
    source = Source("docs", Strategy.VECTOR, "docs", {"path": str(tmp_path / "documents.json")})
    rows, evidence = DocumentConnector(semantic=True).execute("evidence support deterioration remediation", "evidence support deterioration remediation", source)
    assert rows[0]["locator"] == "guide-grounding-01"
    assert evidence[0].score > 0


def test_full_text_retrieval_matches_exact_error_code(tmp_path):
    prepare(tmp_path)
    source = Source("docs", Strategy.FULL_TEXT, "docs", {"path": str(tmp_path / "documents.json")})
    rows, _ = DocumentConnector(semantic=False).execute("EVAL-217", "EVAL-217", source)
    assert rows[0]["locator"] == "report-eval-217"


def test_graph_requires_named_entity(tmp_path):
    import pytest

    prepare(tmp_path)
    source = Source("graph", Strategy.GRAPH, "graph", {"path": str(tmp_path / "graph.json")})
    with pytest.raises(ValueError, match="known entity"):
        GraphConnector().execute("show dependencies", "show dependencies", source)
