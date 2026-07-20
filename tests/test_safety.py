import sqlite3
from pathlib import Path

import pytest

from vaqp.catalog import Source
from vaqp.connectors.sqlite import SQLiteConnector
from vaqp.models import Strategy


def test_sql_connector_rejects_mutations(tmp_path: Path):
    database = tmp_path / "test.db"
    sqlite3.connect(database).close()
    source = Source("test", Strategy.SQL, "test", {"path": str(database)})
    with pytest.raises(ValueError):
        SQLiteConnector().execute("DROP TABLE telemetry", "drop it", source)

