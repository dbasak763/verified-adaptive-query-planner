from __future__ import annotations

import re
import sqlite3

from ..catalog import Source
from ..models import Evidence


class SQLiteConnector:
    _forbidden = re.compile(r"\b(insert|update|delete|drop|alter|attach|detach|pragma|vacuum|create|replace)\b", re.I)

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        if not query.lstrip().lower().startswith(("select", "with")) or self._forbidden.search(query):
            raise ValueError("only read-only SELECT/CTE queries are allowed")
        connection = sqlite3.connect(f"file:{source.config['path']}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            rows = [dict(row) for row in connection.execute(query).fetchmany(100)]
        finally:
            connection.close()
        evidence = [Evidence(source=source.name, locator=f"row:{i}", content=str(row), metadata={"query": query}) for i, row in enumerate(rows, 1)]
        return rows, evidence

