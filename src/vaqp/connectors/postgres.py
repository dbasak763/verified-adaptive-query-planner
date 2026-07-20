from __future__ import annotations

import re

from ..catalog import Source
from ..models import Evidence


class PostgresConnector:
    _forbidden = re.compile(r"\b(insert|update|delete|drop|alter|copy|grant|revoke|truncate|create|replace|call|do)\b", re.I)

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        normalized = query.strip().rstrip(";")
        if ";" in normalized or not normalized.lower().startswith(("select", "with")) or self._forbidden.search(normalized):
            raise ValueError("only one read-only SELECT/CTE query is allowed")
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("install the 'production' extra to use PostgreSQL") from exc
        with psycopg.connect(source.config["dsn"], row_factory=dict_row) as connection, connection.transaction(), connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute("SET LOCAL statement_timeout = '5s'")
            cursor.execute(normalized)
            rows = cursor.fetchmany(100)
        evidence = [Evidence(source=source.name, locator=f"row:{index}", content=str(row), metadata={"query": normalized}) for index, row in enumerate(rows, 1)]
        return rows, evidence
