from __future__ import annotations

from typing import Protocol

from ..catalog import Source
from ..models import StepResult


class Connector(Protocol):
    def execute(self, query: str, question: str, source: Source) -> tuple[object, list]: ...

