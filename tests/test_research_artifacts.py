import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_frozen_research_splits_match_manifest():
    data_dir = ROOT / "evaluation" / "research_data"
    manifest = json.loads((data_dir / "manifest.json").read_text())
    template_sets = {}
    for split, expected in manifest["splits"].items():
        path = data_dir / f"{split}.jsonl"
        records = [json.loads(line) for line in path.read_text().splitlines()]
        assert len(records) == expected["records"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected["sha256"]
        counts = Counter(record["expected_strategy"] for record in records)
        assert set(counts.values()) == {expected["per_strategy"]}
        template_sets[split] = {record["template_id"] for record in records}
    assert template_sets["train"].isdisjoint(template_sets["validation"])
    assert template_sets["train"].isdisjoint(template_sets["test"])
    assert template_sets["validation"].isdisjoint(template_sets["test"])


def test_committed_research_report_meets_claimed_thresholds():
    report = json.loads((ROOT / "evaluation" / "results" / "research_report.json").read_text())
    routers = report["routers"]
    test_digest = hashlib.sha256((ROOT / "evaluation" / "research_data" / "test.jsonl").read_bytes()).hexdigest()
    assert report["dataset"]["records"] == 480
    assert report["dataset"]["sha256"] == test_digest
    assert report["llm_baseline"]["dataset_sha256"] == test_digest
    assert report["llm_baseline"]["records"] == 480
    assert routers["learned"]["accuracy"] >= 0.94
    assert routers["learned"]["ece_10_bin"] <= 0.03
    assert routers["prompted_language_model"]["accuracy"] >= 0.6
    assert report["llm_baseline"]["model"] == "Qwen/Qwen2.5-1.5B-Instruct"
    for baseline in ("heuristic", "fixed_sql", "fixed_vector", "fixed_graph", "prompted_language_model"):
        comparison = report["comparisons"][baseline]
        assert comparison["accuracy_difference"] > 0
        assert comparison["bootstrap_95_ci"][0] > 0
        assert comparison["mcnemar"]["exact_two_sided_p"] < 0.05
