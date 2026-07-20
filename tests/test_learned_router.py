import hashlib
import json
from pathlib import Path

from vaqp.catalog import Catalog
from vaqp.demo import prepare
from vaqp.learned_router import LearnedRouter, RouterClassifier, RouterModel
from vaqp.models import Strategy

ROOT = Path(__file__).resolve().parents[1]


def test_packaged_learned_router_routes_unseen_templates(tmp_path):
    planner = LearnedRouter.packaged()
    catalog = Catalog.demo(prepare(tmp_path))
    cases = {
        "Give me the mean groundedness split across benchmark": Strategy.SQL,
        "Walk the provenance chain beginning with dataset-support-v2": Strategy.GRAPH,
        "Surface meaningfully related material on citation regression": Strategy.VECTOR,
        "Locate EVAL-217 as a literal token": Strategy.FULL_TEXT,
        "Enumerate tree entries compatible with python311": Strategy.HIERARCHICAL,
        "Give an overview of temperature scaling": Strategy.DIRECT,
    }
    for question, expected in cases.items():
        plan = planner.plan(question, catalog)
        assert plan.steps[0].strategy == expected
        assert 0 <= plan.steps[0].confidence <= 1
        assert plan.planner == "learned-hash-softmax-v1"


def test_router_model_round_trip_and_calibration(tmp_path):
    records = [
        {"question": "count benchmark rows", "expected_strategy": "sql"},
        {"question": "average evaluation score", "expected_strategy": "sql"},
        {"question": "trace model lineage", "expected_strategy": "graph"},
        {"question": "follow dataset dependencies", "expected_strategy": "graph"},
        {"question": "find similar guidance", "expected_strategy": "vector"},
        {"question": "semantic retrieval", "expected_strategy": "vector"},
        {"question": "find exact code", "expected_strategy": "full_text"},
        {"question": "literal phrase lookup", "expected_strategy": "full_text"},
        {"question": "read nested registry", "expected_strategy": "hierarchical"},
        {"question": "query xml artifacts", "expected_strategy": "hierarchical"},
        {"question": "define gradient descent", "expected_strategy": "direct"},
        {"question": "what is classification", "expected_strategy": "direct"},
    ]
    classifier = RouterClassifier.train(records, dimensions=64, epochs=4)
    temperature = classifier.calibrate(records)
    assert 0.2 <= temperature <= 3
    path = tmp_path / "model.json"
    classifier.model.save(path)
    loaded = RouterClassifier(RouterModel.load(path))
    assert loaded.predict("trace model lineage")[0] == classifier.predict("trace model lineage")[0]


def test_packaged_model_records_frozen_training_hashes():
    model = json.loads((ROOT / "src" / "vaqp" / "data" / "router_model.json").read_text())
    metadata = model["metadata"]
    for split in ("train", "validation"):
        data = ROOT / "evaluation" / "research_data" / f"{split}.jsonl"
        assert metadata[f"{split}_sha256"] == hashlib.sha256(data.read_bytes()).hexdigest()
