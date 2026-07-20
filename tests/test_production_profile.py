import pytest

from vaqp.catalog import Catalog
from vaqp.demo import prepare
from vaqp.engine import QueryEngine
from vaqp.models import Strategy


def test_production_catalog_requires_configuration(tmp_path, monkeypatch):
    for name in ("VAQP_POSTGRES_DSN", "VAQP_NEO4J_URI", "VAQP_NEO4J_USER", "VAQP_NEO4J_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValueError, match="missing production configuration"):
        Catalog.production(tmp_path)


def test_production_profile_selects_real_adapters(tmp_path, monkeypatch):
    prepare(tmp_path)
    monkeypatch.setenv("VAQP_POSTGRES_DSN", "postgresql://example")
    monkeypatch.setenv("VAQP_NEO4J_URI", "bolt://example")
    monkeypatch.setenv("VAQP_NEO4J_USER", "neo4j")
    monkeypatch.setenv("VAQP_NEO4J_PASSWORD", "secret")
    engine = QueryEngine(Catalog.production(tmp_path))
    assert type(engine.connectors[Strategy.SQL]).__name__ == "PostgresConnector"
    assert type(engine.connectors[Strategy.GRAPH]).__name__ == "Neo4jConnector"
    assert type(engine.connectors[Strategy.VECTOR]).__name__ == "Neo4jVectorConnector"
