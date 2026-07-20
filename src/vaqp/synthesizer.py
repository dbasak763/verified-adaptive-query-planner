from __future__ import annotations

import json

from .models import StepResult, Strategy


class GroundedSynthesizer:
    """Builds a deterministic answer whose claims retain evidence locators."""

    def synthesize(self, results: list[StepResult], verified: bool) -> str:
        sections = [self._section(result) for result in results]
        status = "Verified" if verified else "Unverified"
        return f"{status} answer. " + " ".join(sections)

    @staticmethod
    def _section(result: StepResult) -> str:
        if result.error:
            return f"{result.step.id} failed: {result.error}."
        citations = " ".join(f"[{item.source}:{item.locator}]" for item in result.evidence[:5])
        if result.step.strategy == Strategy.DIRECT and isinstance(result.answer, dict):
            summary = result.answer.get("answer", str(result.answer))
        elif isinstance(result.answer, list):
            summary = f"{result.step.strategy.value} returned {len(result.answer)} result(s): {json.dumps(result.answer[:5], sort_keys=True)}"
        else:
            summary = f"{result.step.strategy.value} returned: {str(result.answer)[:1000]}"
        repair = " Repaired through the fallback route." if result.repaired else ""
        return f"{summary}. {citations}{repair}".strip()
