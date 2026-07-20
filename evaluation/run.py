from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean

from vaqp.catalog import Catalog
from vaqp.demo import prepare
from vaqp.engine import QueryEngine


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-routing-accuracy", type=float, default=0.0)
    parser.add_argument("--min-verification-pass-rate", type=float, default=0.0)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    data_dir = root / "build" / "evaluation-data"
    prepare(data_dir, reset=True)
    engine = QueryEngine(Catalog.demo(data_dir))
    cases = [json.loads(line) for line in (root / "evaluation" / "questions.jsonl").read_text().splitlines() if line]
    records = []
    for case in cases:
        response = engine.query(case["question"])
        actual = response.plan.steps[0].strategy.value
        records.append(
            {
                **case,
                "actual_strategy": actual,
                "route_correct": actual == case["expected_strategy"],
                "verified": response.verification.passed,
                "latency_ms": round(response.total_latency_ms, 3),
            }
        )
    summary = {
        "cases": len(records),
        "routing_accuracy": sum(record["route_correct"] for record in records) / len(records),
        "verification_pass_rate": sum(record["verified"] for record in records) / len(records),
        "mean_latency_ms": round(mean(record["latency_ms"] for record in records), 3),
        "records": records,
    }
    print(json.dumps(summary, indent=2))
    if summary["routing_accuracy"] < args.min_routing_accuracy:
        raise SystemExit("routing accuracy below required threshold")
    if summary["verification_pass_rate"] < args.min_verification_pass_rate:
        raise SystemExit("verification pass rate below required threshold")


if __name__ == "__main__":
    main()
