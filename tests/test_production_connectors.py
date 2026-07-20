import sys
from datetime import UTC, datetime
from decimal import Decimal
from types import ModuleType, SimpleNamespace

import pytest

from vaqp.catalog import Source
from vaqp.connectors.neo4j import Neo4jConnector
from vaqp.connectors.neo4j_vector import Neo4jVectorConnector
from vaqp.connectors.postgres import PostgresConnector
from vaqp.models import Strategy


class Context:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_postgres_connector_uses_read_only_transaction(monkeypatch):
    executed = []

    class Connection(Context):
        def transaction(self):
            return Context()

        def cursor(self):
            return self

        def execute(self, query):
            executed.append(query)

        def fetchmany(self, limit):
            assert limit == 100
            return [{"benchmark": "faq-rag", "score": Decimal("0.91"), "evaluated_at": datetime(2026, 7, 18, tzinfo=UTC)}]

    psycopg = ModuleType("psycopg")
    psycopg.connect = lambda *args, **kwargs: Connection()
    rows_module = ModuleType("psycopg.rows")
    rows_module.dict_row = object()
    monkeypatch.setitem(sys.modules, "psycopg", psycopg)
    monkeypatch.setitem(sys.modules, "psycopg.rows", rows_module)
    source = Source("postgres", Strategy.SQL, "postgres", {"dsn": "postgresql://test"})
    rows, evidence = PostgresConnector().execute("SELECT benchmark, COUNT(*) FROM evaluations GROUP BY benchmark", "count", source)
    assert rows[0]["benchmark"] == "faq-rag"
    assert rows[0]["score"] == 0.91
    assert rows[0]["evaluated_at"] == "2026-07-18T00:00:00+00:00"
    assert executed[0] == "SET TRANSACTION READ ONLY"
    assert evidence[0].source == "postgres"


def test_postgres_connector_rejects_mutation_before_connecting():
    source = Source("postgres", Strategy.SQL, "postgres", {"dsn": "postgresql://test"})
    with pytest.raises(ValueError):
        PostgresConnector().execute("DELETE FROM evaluations", "delete", source)


def test_neo4j_connector_uses_parameterized_bounded_query(monkeypatch):
    calls = []

    class Driver(Context):
        def execute_query(self, query, **kwargs):
            calls.append((query, kwargs))
            return SimpleNamespace(records=[{"from": "pipeline-rag-eval", "relation": "PRODUCES", "to": "model-router-v1"}])

    graph_database = SimpleNamespace(driver=lambda *args, **kwargs: Driver())
    neo4j = ModuleType("neo4j")
    neo4j.GraphDatabase = graph_database
    monkeypatch.setitem(sys.modules, "neo4j", neo4j)
    source = Source(
        "neo4j",
        Strategy.GRAPH,
        "neo4j",
        {"uri": "bolt://test", "user": "neo4j", "password": "secret", "database": "neo4j"},
    )
    rows, evidence = Neo4jConnector().execute("pipeline-rag-eval", "Which model was produced by pipeline-rag-eval?", source)
    assert rows[0]["to"] == "model-router-v1"
    assert "[*1..2]" in calls[0][0]
    assert calls[0][1]["entity"] == "pipeline-rag-eval"
    assert evidence[0].locator == "neo4j-edge:1"


def test_neo4j_vector_connector_creates_and_queries_index(tmp_path, monkeypatch):
    from vaqp.demo import prepare

    prepare(tmp_path)
    calls = []

    class Driver(Context):
        def execute_query(self, query, **kwargs):
            calls.append((query, kwargs))
            if "queryNodes" in query:
                return SimpleNamespace(
                    records=[
                        {
                            "id": "guide-grounding-01",
                            "title": "Recovering from low grounding scores",
                            "body": "Restore the last validated index.",
                            "score": 0.91,
                        }
                    ]
                )
            return SimpleNamespace(records=[])

    graph_database = SimpleNamespace(driver=lambda *args, **kwargs: Driver())
    neo4j = ModuleType("neo4j")
    neo4j.GraphDatabase = graph_database
    monkeypatch.setitem(sys.modules, "neo4j", neo4j)
    source = Source(
        "neo4j-vector",
        Strategy.VECTOR,
        "vectors",
        {"uri": "bolt://test", "user": "neo4j", "password": "secret", "path": str(tmp_path / "documents.json")},
    )
    rows, evidence = Neo4jVectorConnector().execute("grounding recovery", "grounding recovery", source)
    assert rows[0]["locator"] == "guide-grounding-01"
    assert evidence[0].score == 0.91
    assert any("CREATE VECTOR INDEX" in query for query, _ in calls)
    query_call = next(kwargs for query, kwargs in calls if "queryNodes" in query)
    assert len(query_call["embedding"]) == 384
