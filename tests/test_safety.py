import sqlite3
from pathlib import Path

import pytest

from vaqp.catalog import Source
from vaqp.connectors.hierarchical import HierarchicalConnector
from vaqp.connectors.sqlite import SQLiteConnector
from vaqp.models import Strategy


def test_sql_connector_rejects_mutations(tmp_path: Path):
    database = tmp_path / "test.db"
    sqlite3.connect(database).close()
    source = Source("test", Strategy.SQL, "test", {"path": str(database)})
    with pytest.raises(ValueError):
        SQLiteConnector().execute("DROP TABLE evaluations", "drop it", source)


@pytest.mark.parametrize(
    "query",
    [
        "SELECT 1; DROP TABLE evaluations",
        "SELECT 1 -- hidden mutation",
        "WITH changed AS (DELETE FROM evaluations RETURNING *) SELECT * FROM changed",
    ],
)
def test_sql_connector_rejects_stacked_or_disguised_mutations(tmp_path: Path, query: str):
    database = tmp_path / "test.db"
    sqlite3.connect(database).close()
    source = Source("test", Strategy.SQL, "test", {"path": str(database)})
    with pytest.raises(ValueError):
        SQLiteConnector().execute(query, "unsafe", source)


def test_hierarchical_connector_rejects_entities(tmp_path: Path):
    path = tmp_path / "unsafe.xml"
    path.write_text('<!DOCTYPE x [<!ENTITY leak SYSTEM "file:///etc/passwd">]><inventory/>')
    source = Source("xml", Strategy.HIERARCHICAL, "test", {"path": str(path)})
    with pytest.raises(ValueError, match="DTD"):
        HierarchicalConnector().execute(".//device", "inventory", source)
