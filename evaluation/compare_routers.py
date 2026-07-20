from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections import Counter
from pathlib import Path
from statistics import mean
from time import perf_counter_ns

from vaqp.catalog import Catalog, Source
from vaqp.learned_router import LearnedRouter
from vaqp.models import Strategy
from vaqp.planner import HeuristicPlanner

LABELS = tuple(Strategy)
ROUTE_COSTS = {strategy: HeuristicPlanner.cost(strategy) for strategy in LABELS}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def validate_frozen_split(data_dir: Path, split: str) -> list[dict]:
    manifest = json.loads((data_dir / "manifest.json").read_text())
    path = data_dir / f"{split}.jsonl"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    expected = manifest["splits"][split]
    records = read_jsonl(path)
    if digest != expected["sha256"] or len(records) != expected["records"]:
        raise ValueError(f"{split} split does not match its frozen manifest")
    return records


def validate_model_provenance(data_dir: Path, model_path: Path) -> dict:
    payload = json.loads(model_path.read_text())
    metadata = payload["metadata"]
    for split in ("train", "validation"):
        digest = hashlib.sha256((data_dir / f"{split}.jsonl").read_bytes()).hexdigest()
        if metadata.get(f"{split}_sha256") != digest:
            raise ValueError(f"router model was not trained from the frozen {split} split")
    return payload


def probability_vector(predicted: Strategy, confidence: float) -> dict[Strategy, float]:
    bounded = min(max(float(confidence), 1 / len(LABELS)), 1.0)
    remainder = (1.0 - bounded) / (len(LABELS) - 1)
    return {label: bounded if label == predicted else remainder for label in LABELS}


def catalog() -> Catalog:
    value = Catalog()
    for strategy in LABELS:
        value.register(Source(f"benchmark-{strategy.value}", strategy, "research benchmark"))
    return value


def learned_predictions(records: list[dict], model_path: Path) -> list[dict]:
    router = LearnedRouter.from_path(model_path)
    output = []
    for record in records:
        started = perf_counter_ns()
        predicted, confidence, probabilities = router.classifier.predict(record["question"])
        latency_ms = (perf_counter_ns() - started) / 1_000_000
        output.append(
            {
                "id": record["id"],
                "predicted": predicted,
                "confidence": confidence,
                "probabilities": probabilities,
                "latency_ms": latency_ms,
                "router_cost_usd": 0.0,
                "parse_valid": True,
            }
        )
    return output


def heuristic_predictions(records: list[dict]) -> list[dict]:
    planner = HeuristicPlanner()
    benchmark_catalog = catalog()
    output = []
    for record in records:
        started = perf_counter_ns()
        step = planner.plan(record["question"], benchmark_catalog).steps[0]
        latency_ms = (perf_counter_ns() - started) / 1_000_000
        output.append(
            {
                "id": record["id"],
                "predicted": step.strategy,
                "confidence": step.confidence,
                "probabilities": probability_vector(step.strategy, step.confidence),
                "latency_ms": latency_ms,
                "router_cost_usd": 0.0,
                "parse_valid": True,
            }
        )
    return output


def fixed_predictions(records: list[dict], strategy: Strategy) -> list[dict]:
    probabilities = probability_vector(strategy, 1.0)
    return [
        {
            "id": record["id"],
            "predicted": strategy,
            "confidence": 1.0,
            "probabilities": probabilities,
            "latency_ms": 0.0,
            "router_cost_usd": 0.0,
            "parse_valid": True,
        }
        for record in records
    ]


def replay_llm_predictions(records: list[dict], path: Path) -> tuple[list[dict], dict]:
    payload = json.loads(path.read_text())
    rows = {row["id"]: row for row in payload["predictions"]}
    if set(rows) != {record["id"] for record in records}:
        raise ValueError("LLM baseline predictions do not cover the frozen held-out split exactly")
    output = []
    for record in records:
        row = rows[record["id"]]
        predicted = Strategy(row["predicted_strategy"])
        confidence = float(row["confidence"])
        probabilities = row.get("probabilities")
        normalized = {Strategy(label): float(value) for label, value in probabilities.items()} if probabilities else probability_vector(predicted, confidence)
        output.append(
            {
                "id": record["id"],
                "predicted": predicted,
                "confidence": confidence,
                "probabilities": normalized,
                "latency_ms": float(row["latency_ms"]),
                "router_cost_usd": float(row.get("cost_usd", 0.0)),
                "parse_valid": bool(row.get("parse_valid", True)),
            }
        )
    return output, payload["metadata"]


def expected_calibration_error(correct: list[bool], confidences: list[float], bins: int = 10) -> tuple[float, list[dict]]:
    details = []
    total = len(correct)
    error = 0.0
    for index in range(bins):
        lower, upper = index / bins, (index + 1) / bins
        positions = [position for position, confidence in enumerate(confidences) if lower <= confidence <= upper and (index == bins - 1 or confidence < upper)]
        if not positions:
            continue
        bin_accuracy = mean(correct[position] for position in positions)
        bin_confidence = mean(confidences[position] for position in positions)
        error += len(positions) / total * abs(bin_accuracy - bin_confidence)
        details.append({"lower": lower, "upper": upper, "count": len(positions), "accuracy": bin_accuracy, "confidence": bin_confidence})
    return error, details


def metrics(records: list[dict], predictions: list[dict]) -> dict:
    expected = [Strategy(record["expected_strategy"]) for record in records]
    predicted = [row["predicted"] for row in predictions]
    correct = [left == right and row["parse_valid"] for left, right, row in zip(expected, predicted, predictions, strict=True)]
    confidences = [row["confidence"] for row in predictions]
    ece, reliability = expected_calibration_error(correct, confidences)
    f1_values = []
    for label in LABELS:
        true_positive = sum(left == label and right == label and row["parse_valid"] for left, right, row in zip(expected, predicted, predictions, strict=True))
        false_positive = sum(row["parse_valid"] and left != label and right == label for left, right, row in zip(expected, predicted, predictions, strict=True))
        false_negative = sum(left == label and (right != label or not row["parse_valid"]) for left, right, row in zip(expected, predicted, predictions, strict=True))
        denominator = 2 * true_positive + false_positive + false_negative
        f1_values.append(2 * true_positive / denominator if denominator else 0.0)
    brier = mean(sum((row["probabilities"][label] - (1.0 if actual == label else 0.0)) ** 2 for label in LABELS) for actual, row in zip(expected, predictions, strict=True))
    nll = -mean(math.log(max(row["probabilities"][actual], 1e-12)) for actual, row in zip(expected, predictions, strict=True))
    return {
        "accuracy": mean(correct),
        "macro_f1": mean(f1_values),
        "ece_10_bin": ece,
        "brier_score": brier,
        "negative_log_likelihood": nll,
        "mean_confidence": mean(confidences),
        "mean_router_latency_ms": mean(row["latency_ms"] for row in predictions),
        "p95_router_latency_ms": sorted(row["latency_ms"] for row in predictions)[int(0.95 * (len(predictions) - 1))],
        "mean_normalized_route_cost": mean(ROUTE_COSTS[row["predicted"]] for row in predictions),
        "total_router_cost_usd": sum(row["router_cost_usd"] for row in predictions),
        "correct": correct,
        "reliability_bins": reliability,
        "confusion": dict(Counter(f"{actual.value}->{guess.value if row['parse_valid'] else 'invalid'}" for actual, guess, row in zip(expected, predicted, predictions, strict=True))),
    }


def exact_mcnemar(left: list[bool], right: list[bool]) -> dict:
    left_only = sum(a and not b for a, b in zip(left, right, strict=True))
    right_only = sum(b and not a for a, b in zip(left, right, strict=True))
    discordant = left_only + right_only
    if discordant == 0:
        p_value = 1.0
    else:
        tail = sum(math.comb(discordant, index) for index in range(min(left_only, right_only) + 1)) / (2**discordant)
        p_value = min(1.0, 2 * tail)
    return {"left_correct_right_wrong": left_only, "right_correct_left_wrong": right_only, "discordant": discordant, "exact_two_sided_p": p_value}


def bootstrap_difference(left: list[bool], right: list[bool], iterations: int = 5000) -> list[float]:
    rng = random.Random(763)
    differences = []
    for _ in range(iterations):
        positions = [rng.randrange(len(left)) for _ in left]
        differences.append(mean(left[position] for position in positions) - mean(right[position] for position in positions))
    differences.sort()
    return [differences[int(0.025 * iterations)], differences[int(0.975 * iterations)]]


def pareto_front(results: dict[str, dict]) -> list[str]:
    names = []
    for name, value in results.items():
        dominated = any(
            other != name
            and candidate["accuracy"] >= value["accuracy"]
            and candidate["mean_router_latency_ms"] <= value["mean_router_latency_ms"]
            and candidate["mean_normalized_route_cost"] <= value["mean_normalized_route_cost"]
            and candidate["total_router_cost_usd"] <= value["total_router_cost_usd"]
            and (
                candidate["accuracy"] > value["accuracy"]
                or candidate["mean_router_latency_ms"] < value["mean_router_latency_ms"]
                or candidate["mean_normalized_route_cost"] < value["mean_normalized_route_cost"]
                or candidate["total_router_cost_usd"] < value["total_router_cost_usd"]
            )
            for other, candidate in results.items()
        )
        if not dominated:
            names.append(name)
    return names


def markdown_report(report: dict) -> str:
    lines = [
        "# Router comparison on the frozen held-out split",
        "",
        f"Dataset: **{report['dataset']['records']}** held-out questions, balanced across six strategies and generated from templates disjoint from training and validation.",
        "",
        "| Router | Accuracy | Macro F1 | ECE ↓ | Brier ↓ | Mean latency (ms) ↓ | Route cost ↓ | Router cost (USD) ↓ |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, value in report["routers"].items():
        lines.append(
            f"| {name} | {value['accuracy']:.3f} | {value['macro_f1']:.3f} | {value['ece_10_bin']:.3f} | {value['brier_score']:.3f} | "
            f"{value['mean_router_latency_ms']:.4f} | {value['mean_normalized_route_cost']:.3f} | {value['total_router_cost_usd']:.6f} |"
        )
    lines.extend(["", f"Pareto-efficient routers: **{', '.join(report['pareto_front'])}**.", "", "## Paired significance tests", ""])
    for name, value in report["comparisons"].items():
        lines.append(
            f"- Learned vs. {name}: accuracy difference {value['accuracy_difference']:+.3f}, 95% paired-bootstrap CI "
            f"[{value['bootstrap_95_ci'][0]:+.3f}, {value['bootstrap_95_ci'][1]:+.3f}], exact McNemar p={value['mcnemar']['exact_two_sided_p']:.3g}."
        )
    lines.extend(
        [
            "",
            "## Interpretation boundaries",
            "",
            "The split is frozen, balanced, and template-disjoint, but generated from a documented AI-reliability domain grammar. "
            "Results establish controlled routing behavior, not broad natural-language generalization. Router latency excludes downstream query execution. "
            "Normalized route cost is an explicit planning proxy; only the prompted-model baseline can incur measured inference spend.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Compare learned, heuristic, LLM, and fixed-route baselines")
    parser.add_argument("--data-dir", type=Path, default=root / "evaluation" / "research_data")
    parser.add_argument("--model", type=Path, default=root / "src" / "vaqp" / "data" / "router_model.json")
    parser.add_argument("--llm-predictions", type=Path, default=root / "evaluation" / "results" / "llm_predictions.json")
    parser.add_argument("--output-dir", type=Path, default=root / "evaluation" / "results")
    parser.add_argument("--require-llm", action="store_true")
    parser.add_argument("--min-learned-accuracy", type=float, default=0.9)
    args = parser.parse_args()
    records = validate_frozen_split(args.data_dir, "test")
    model_payload = validate_model_provenance(args.data_dir, args.model)
    test_digest = hashlib.sha256((args.data_dir / "test.jsonl").read_bytes()).hexdigest()
    prediction_sets = {
        "learned": learned_predictions(records, args.model),
        "heuristic": heuristic_predictions(records),
        "fixed_sql": fixed_predictions(records, Strategy.SQL),
        "fixed_vector": fixed_predictions(records, Strategy.VECTOR),
        "fixed_graph": fixed_predictions(records, Strategy.GRAPH),
    }
    llm_metadata = None
    if args.llm_predictions.is_file():
        prediction_sets["prompted_language_model"], llm_metadata = replay_llm_predictions(records, args.llm_predictions)
        if llm_metadata.get("dataset_sha256") != test_digest or llm_metadata.get("records") != len(records):
            raise ValueError("LLM baseline was not evaluated on the frozen held-out split")
    elif args.require_llm:
        raise SystemExit(f"required LLM predictions not found: {args.llm_predictions}")
    router_results = {name: metrics(records, predictions) for name, predictions in prediction_sets.items()}
    learned = router_results["learned"]
    comparisons = {}
    for name, value in router_results.items():
        if name == "learned":
            continue
        comparisons[name] = {
            "accuracy_difference": learned["accuracy"] - value["accuracy"],
            "bootstrap_95_ci": bootstrap_difference(learned["correct"], value["correct"]),
            "mcnemar": exact_mcnemar(learned["correct"], value["correct"]),
        }
    serializable_results = {name: {key: value for key, value in metrics_.items() if key != "correct"} for name, metrics_ in router_results.items()}
    report = {
        "schema_version": 1,
        "dataset": {"records": len(records), "sha256": test_digest, "balanced_classes": 6, "template_disjoint": True},
        "model": model_payload["metadata"],
        "llm_baseline": llm_metadata,
        "routers": serializable_results,
        "pareto_front": pareto_front(serializable_results),
        "comparisons": comparisons,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "research_report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    (args.output_dir / "research_report.md").write_text(markdown_report(report))
    print(json.dumps(report, indent=2, sort_keys=True))
    if learned["accuracy"] < args.min_learned_accuracy:
        raise SystemExit("learned-router accuracy below required threshold")
    for baseline in ("fixed_sql", "fixed_vector", "fixed_graph"):
        if comparisons[baseline]["accuracy_difference"] <= 0 or comparisons[baseline]["mcnemar"]["exact_two_sided_p"] >= 0.05:
            raise SystemExit(f"learned router did not significantly outperform {baseline}")


if __name__ == "__main__":
    main()
