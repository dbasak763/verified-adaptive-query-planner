from pathlib import Path

from vaqp.catalog import Catalog
from vaqp.demo import initialize
from vaqp.models import Strategy
from vaqp.planner import HeuristicPlanner


def catalog(tmp_path: Path) -> Catalog:
    initialize(tmp_path)
    return Catalog.demo(tmp_path)


def test_routes_representative_questions(tmp_path):
    planner = HeuristicPlanner()
    cases = {
        "average signal quality by region": Strategy.SQL,
        "devices connected to tower-7": Strategy.GRAPH,
        "runbook for similar signal degradation": Strategy.VECTOR,
        "exact error code RAN-204": Strategy.FULL_TEXT,
        "inventory devices using model XR5": Strategy.HIERARCHICAL,
        "what is a query planner": Strategy.DIRECT,
    }
    for question, expected in cases.items():
        assert planner.plan(question, catalog(tmp_path)).steps[0].strategy == expected


def test_decomposes_multi_part_question(tmp_path):
    plan = HeuristicPlanner().plan("count measurements by region and then find the runbook for degradation", catalog(tmp_path))
    assert [step.strategy for step in plan.steps] == [Strategy.SQL, Strategy.VECTOR]

