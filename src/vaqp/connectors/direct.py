from __future__ import annotations

from ..catalog import Source


class DirectConnector:
    def execute(self, query: str, question: str, source: Source) -> tuple[object, list]:
        return {"message": "No private-data retrieval was required.", "question": question}, []

