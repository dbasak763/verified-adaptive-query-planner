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
            CREATE TABLE IF NOT EXISTS evaluations (
                run_id TEXT NOT NULL, model_family TEXT NOT NULL, benchmark TEXT NOT NULL,
                faithfulness_score DOUBLE PRECISION NOT NULL, groundedness_score DOUBLE PRECISION NOT NULL,
                token_cost_usd DOUBLE PRECISION NOT NULL, evaluated_at TIMESTAMPTZ NOT NULL
            )
        """)
        cursor.execute("TRUNCATE evaluations")
        cursor.execute("""
            INSERT INTO evaluations VALUES
                ('eval-101', 'router-small', 'faq-rag', 0.91, 0.88, 0.014, '2026-07-18T10:00:00Z'),
                ('eval-102', 'router-small', 'policy-rag', 0.86, 0.83, 0.012, '2026-07-18T10:01:00Z'),
                ('eval-201', 'router-medium', 'faq-rag', 0.95, 0.93, 0.027, '2026-07-18T10:00:00Z')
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
        sql = query_until_ready(engine, "What is the average faithfulness score by model family?", Strategy.SQL)
        graph = query_until_ready(engine, "Which model was produced by pipeline-rag-eval?", Strategy.GRAPH)
        vector = query_until_ready(engine, "Find the guide for low grounding recovery", Strategy.VECTOR)
        assert sql.results[0].step.strategy == Strategy.SQL
        assert graph.results[0].step.strategy == Strategy.GRAPH
        assert graph.results[0].evidence
        assert vector.results[0].evidence
        print("production profile verified against PostgreSQL and Neo4j")


if __name__ == "__main__":
    main()
