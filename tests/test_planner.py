from pathlib import Path

from vaqp.catalog import Catalog
from vaqp.demo import prepare
from vaqp.models import Strategy
from vaqp.planner import HeuristicPlanner


def catalog(tmp_path: Path) -> Catalog:
    prepare(tmp_path)
    return Catalog.demo(tmp_path)


def test_routes_representative_questions(tmp_path):
    planner = HeuristicPlanner()
    cases = {
        "average faithfulness score by model family": Strategy.SQL,
        "model produced by pipeline-rag-eval": Strategy.GRAPH,
        "similar report for grounding remediation": Strategy.VECTOR,
        "exact evaluation code EVAL-217": Strategy.FULL_TEXT,
        "registry artifacts using runtime python311": Strategy.HIERARCHICAL,
        "what is a query planner": Strategy.DIRECT,
    }
    for question, expected in cases.items():
        assert planner.plan(question, catalog(tmp_path)).steps[0].strategy == expected


def test_decomposes_multi_part_question(tmp_path):
    plan = HeuristicPlanner().plan("count evaluation runs by benchmark and then find the guide for grounding recovery", catalog(tmp_path))
    assert [step.strategy for step in plan.steps] == [Strategy.SQL, Strategy.VECTOR]


def test_average_query_is_portable_between_sqlite_and_postgres(tmp_path):
    step = HeuristicPlanner().plan("What is the average faithfulness score by model family?", catalog(tmp_path)).steps[0]
    assert "ROUND(CAST(AVG(faithfulness_score) AS NUMERIC), 2)" in step.query
