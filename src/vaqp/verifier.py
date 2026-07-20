from __future__ import annotations

from .models import QueryPlan, StepResult, Strategy, VerificationReport


class Verifier:
    """Checks execution safety, provenance, completeness, and result validity."""

    def verify(self, plan: QueryPlan, results: list[StepResult]) -> VerificationReport:
        executed = len(results) == len(plan.steps)
        no_errors = executed and all(result.error is None for result in results)
        non_empty = executed and all(result.answer not in (None, [], "") for result in results)
        retrieved = results
        evidence_coverage = sum(bool(result.evidence) for result in retrieved) / len(retrieved) if retrieved else 1.0
        provenance = all(evidence.source and evidence.locator for result in retrieved for evidence in result.evidence)
        read_only = all(result.step.strategy != Strategy.SQL or result.step.query.lstrip().lower().startswith(("select", "with")) for result in results)
        unique_step_ids = len({step.id for step in plan.steps}) == len(plan.steps)
        bounded_plan_values = all(0 <= step.confidence <= 1 and 0 <= step.estimated_cost <= 1 for step in plan.steps)
        traceable_steps = all(result.step.id in {step.id for step in plan.steps} for result in results)
        checks = {
            "all_steps_executed": executed,
            "no_execution_errors": no_errors,
            "non_empty_results": non_empty,
            "evidence_coverage": evidence_coverage == 1.0,
            "provenance_complete": provenance,
            "read_only_queries": read_only,
            "unique_step_ids": unique_step_ids,
            "bounded_plan_values": bounded_plan_values,
            "traceable_steps": traceable_steps,
        }
        failures = tuple(name for name, passed in checks.items() if not passed)
        return VerificationReport(not failures, evidence_coverage, checks, failures)
