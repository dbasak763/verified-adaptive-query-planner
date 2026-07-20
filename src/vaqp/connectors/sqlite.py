from __future__ import annotations

import re
import sqlite3

from ..catalog import Source
from ..models import Evidence


class SQLiteConnector:
    _forbidden = re.compile(r"\b(insert|update|delete|drop|alter|attach|detach|pragma|vacuum|create|replace)\b", re.I)

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        normalized = query.strip().rstrip(";")
        if len(normalized) > 20_000:
            raise ValueError("query exceeds 20000 characters")
        if ";" in normalized or "--" in normalized or "/*" in normalized:
            raise ValueError("multiple statements and SQL comments are not allowed")
        if not normalized.lower().startswith(("select", "with")) or self._forbidden.search(normalized):
            raise ValueError("only one read-only SELECT/CTE query is allowed")
        connection = sqlite3.connect(f"file:{source.config['path']}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        connection.set_progress_handler(lambda: 1, 2_000_000)
        try:
            rows = [dict(row) for row in connection.execute(normalized).fetchmany(100)]
        finally:
            connection.close()
        evidence = [Evidence(source=source.name, locator=f"row:{i}", content=str(row), metadata={"query": normalized}) for i, row in enumerate(rows, 1)]
        return rows, evidence
