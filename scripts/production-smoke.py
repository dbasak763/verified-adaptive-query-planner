from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path

import psycopg

from vaqp.catalog import Catalog
from vaqp.demo import prepare
from vaqp.engine import QueryEngine
from vaqp.models import Strategy


def connect_postgres():
    last_error = None
    for _ in range(30):
        try:
            return psycopg.connect(os.environ["VAQP_POSTGRES_DSN"])
        except psycopg.OperationalError as exc:
            last_error = exc
            time.sleep(2)
    raise RuntimeError(f"PostgreSQL did not become ready: {last_error}")


def seed_postgres() -> None:
    with connect_postgres() as connection, connection.cursor() as cursor:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS telemetry (
                device_id TEXT NOT NULL, region TEXT NOT NULL, signal_quality DOUBLE PRECISION NOT NULL,
                latency_ms DOUBLE PRECISION NOT NULL, recorded_at TIMESTAMPTZ NOT NULL
            )
        """)
        cursor.execute("TRUNCATE telemetry")
        cursor.execute("""
            INSERT INTO telemetry VALUES
                ('device-101', 'west', 61.0, 48.0, '2026-07-18T10:00:00Z'),
                ('device-102', 'west', 57.0, 54.0, '2026-07-18T10:01:00Z'),
                ('device-201', 'east', 88.0, 21.0, '2026-07-18T10:00:00Z')
        """)


def query_until_ready(engine: QueryEngine, question: str, strategy: Strategy):
    last_response = None
    for _ in range(30):
        last_response = engine.query(question)
        if last_response.verification.passed and last_response.results[0].step.strategy == strategy:
            return last_response
        time.sleep(2)
    raise RuntimeError(f"production query did not pass verification: {last_response}")


def main() -> None:
    seed_postgres()
    with tempfile.TemporaryDirectory(prefix="vaqp-production-") as directory:
        root = prepare(Path(directory))
        engine = QueryEngine(Catalog.production(root))
        sql = query_until_ready(engine, "What is the average signal quality by region?", Strategy.SQL)
        graph = query_until_ready(engine, "Which devices are connected to tower-7?", Strategy.GRAPH)
        vector = query_until_ready(engine, "Find the runbook for signal degradation", Strategy.VECTOR)
        assert sql.results[0].step.strategy == Strategy.SQL
        assert graph.results[0].step.strategy == Strategy.GRAPH
        assert graph.results[0].evidence
        assert vector.results[0].evidence
        print("production profile verified against PostgreSQL and Neo4j")


if __name__ == "__main__":
    main()
