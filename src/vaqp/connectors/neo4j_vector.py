from __future__ import annotations

import json
from pathlib import Path

from ..catalog import Source
from ..models import Evidence
from .documents import HashingEmbedder


class Neo4jVectorConnector:
    """Vector retrieval using a native Neo4j cosine index."""

    index_name = "vaqp_document_embeddings"

    def __init__(self, top_k: int = 3, embedder: HashingEmbedder | None = None) -> None:
        self.top_k = top_k
        self.embedder = embedder or HashingEmbedder()

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        try:
            from neo4j import GraphDatabase
        except ImportError as exc:
            raise RuntimeError("install the 'production' extra to use Neo4j vector retrieval") from exc
        documents = json.loads(Path(source.config["path"]).read_text())
        seeded = [{**document, "embedding": self.embedder.embed(document["title"] + " " + document["body"])} for document in documents]
        database = source.config.get("database", "neo4j")
        with GraphDatabase.driver(source.config["uri"], auth=(source.config["user"], source.config["password"])) as driver:
            driver.execute_query(
                f"""
                CREATE VECTOR INDEX {self.index_name} IF NOT EXISTS
                FOR (document:Document) ON (document.embedding)
                OPTIONS {{indexConfig: {{
                    `vector.dimensions`: {self.embedder.dimensions},
                    `vector.similarity_function`: 'cosine'
                }}}}
                """,
                database_=database,
            )
            driver.execute_query(
                """
                UNWIND $documents AS item
                MERGE (document:Document {id: item.id})
                SET document.title = item.title, document.body = item.body, document.embedding = item.embedding
                """,
                documents=seeded,
                database_=database,
            )
            driver.execute_query("CALL db.awaitIndexes(30)", database_=database)
            result = driver.execute_query(
                """
                CALL db.index.vector.queryNodes($index_name, $top_k, $embedding)
                YIELD node, score
                RETURN node.id AS id, node.title AS title, node.body AS body, score
                ORDER BY score DESC
                """,
                index_name=self.index_name,
                top_k=self.top_k,
                embedding=self.embedder.embed(query),
                database_=database,
            )
            rows = [dict(record) for record in result.records]
        evidence = [Evidence(source=source.name, locator=row["id"], content=row["body"], score=round(row["score"], 4), metadata={"title": row["title"], "index": self.index_name}) for row in rows]
        return [{"locator": item.locator, "title": item.metadata["title"], "score": item.score, "content": item.content} for item in evidence], evidence
