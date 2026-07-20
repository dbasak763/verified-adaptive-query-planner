from __future__ import annotations

import json
import re
from pathlib import Path

from ..catalog import Source
from ..models import Evidence


class Neo4jConnector:
    """Parameterized, bounded traversal over a Neo4j lineage graph."""

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        try:
            from neo4j import GraphDatabase
        except ImportError as exc:
            raise RuntimeError("install the 'production' extra to use Neo4j") from exc
        seed_path = source.config.get("seed_path")
        with GraphDatabase.driver(source.config["uri"], auth=(source.config["user"], source.config["password"])) as driver:
            if seed_path:
                self._seed(driver, Path(seed_path))
            if seed_path:
                graph = json.loads(Path(seed_path).read_text())
                names = [node["id"] for node in graph["nodes"] if re.search(rf"\b{re.escape(node['id'])}\b", question, re.I)]
            else:
                names = re.findall(r"\b[a-z][a-z0-9]*(?:-[a-z0-9]+)+\b", question.lower())
            if not names:
                raise ValueError("graph question must name a known entity")
            cypher = """
                MATCH p=(start:Entity {id: $entity})-[*1..2]-(neighbor:Entity)
                UNWIND relationships(p) AS relationship
                WITH startNode(relationship) AS source, type(relationship) AS relation,
                     endNode(relationship) AS target
                RETURN DISTINCT source.id AS from, relation, target.id AS to
                LIMIT 100
            """
            records = driver.execute_query(cypher, entity=names[0], database_=source.config.get("database", "neo4j")).records
            rows = [dict(record) for record in records]
        evidence = [Evidence(source=source.name, locator=f"neo4j-edge:{index}", content=f"{row['from']} -[{row['relation']}]-> {row['to']}") for index, row in enumerate(rows, 1)]
        return rows, evidence

    @staticmethod
    def _seed(driver, path: Path) -> None:
        graph = json.loads(path.read_text())
        # Avoid an APOC runtime dependency by grouping the small, trusted seed by relationship type.
        with driver.session() as session:
            session.run("UNWIND $nodes AS node MERGE (entity:Entity {id: node.id}) SET entity.kind = node.type", nodes=graph["nodes"]).consume()
            for relationship_type in sorted({edge["type"] for edge in graph["edges"]}):
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", relationship_type):
                    raise ValueError("invalid seed relationship type")
                edges = [edge for edge in graph["edges"] if edge["type"] == relationship_type]
                session.run(
                    f"UNWIND $edges AS edge MATCH (source:Entity {{id: edge.source}}), (target:Entity {{id: edge.target}}) MERGE (source)-[:{relationship_type}]->(target)",
                    edges=edges,
                ).consume()
