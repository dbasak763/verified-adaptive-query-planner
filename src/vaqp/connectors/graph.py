from __future__ import annotations

import json
import re
from collections import defaultdict, deque
from pathlib import Path

from ..catalog import Source
from ..models import Evidence


class GraphConnector:
    """Bounded in-memory graph traversal; replaceable with a Neo4j adapter."""

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        graph = json.loads(Path(source.config["path"]).read_text())
        nodes = {node["id"].lower(): node for node in graph["nodes"]}
        adjacency: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for edge in graph["edges"]:
            adjacency[edge["source"].lower()].append((edge["target"].lower(), edge["type"]))
            adjacency[edge["target"].lower()].append((edge["source"].lower(), edge["type"]))
        mentioned = [node_id for node_id in nodes if re.search(rf"\b{re.escape(node_id)}\b", question.lower())]
        if not mentioned:
            raise ValueError("graph question must name a known entity")
        start = mentioned[0]
        queue = deque([(start, 0)])
        visited = {start}
        seen_edges: set[tuple[str, str]] = set()
        paths = []
        while queue:
            current, depth = queue.popleft()
            if depth == 2:
                continue
            for target, relation in adjacency[current]:
                edge_key = tuple(sorted((current, target)))
                if edge_key not in seen_edges:
                    seen_edges.add(edge_key)
                    paths.append({"from": nodes[current]["id"], "relation": relation, "to": nodes[target]["id"]})
                if target not in visited:
                    visited.add(target)
                    queue.append((target, depth + 1))
        evidence = [Evidence(source=source.name, locator=f"edge:{i}", content=f"{p['from']} -[{p['relation']}]-> {p['to']}") for i, p in enumerate(paths, 1)]
        return paths, evidence
