from __future__ import annotations

import re
from pathlib import Path
from xml.etree import ElementTree

from ..catalog import Source
from ..models import Evidence


class HierarchicalConnector:
    """Safe ElementTree evaluator for the demo subset; the legacy XQuery JAR can replace it."""

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        if len(query) > 1000 or ".." in query or query.startswith("/") or not re.fullmatch(r"[.\w/@\[\]='\"-]+", query):
            raise ValueError("unsupported or unsafe hierarchical query")
        path = Path(source.config["path"])
        if path.stat().st_size > 10_000_000:
            raise ValueError("XML input exceeds 10 MB")
        raw = path.read_bytes()
        if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
            raise ValueError("DTD and entity declarations are not allowed")
        root = ElementTree.fromstring(raw)
        elements = root.findall(query)
        rows = [{child.tag: (child.text or "").strip() for child in element} | dict(element.attrib) for element in elements[:100]]
        evidence = [Evidence(source=source.name, locator=f"xpath:{query}[{i}]", content=str(row), metadata={"query": query}) for i, row in enumerate(rows, 1)]
        return rows, evidence
