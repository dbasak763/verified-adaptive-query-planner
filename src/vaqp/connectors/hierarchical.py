from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree

from ..catalog import Source
from ..models import Evidence


class HierarchicalConnector:
    """Safe ElementTree evaluator for the demo subset; the legacy XQuery JAR can replace it."""

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        if ".." in query or query.startswith("/"):
            raise ValueError("absolute and parent paths are not allowed")
        root = ElementTree.parse(Path(source.config["path"])).getroot()
        elements = root.findall(query)
        rows = [{child.tag: (child.text or "").strip() for child in element} | dict(element.attrib) for element in elements[:100]]
        evidence = [Evidence(source=source.name, locator=f"xpath:{query}[{i}]", content=str(row), metadata={"query": query}) for i, row in enumerate(rows, 1)]
        return rows, evidence

