from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from vaqp.learned_router import RouterClassifier
from vaqp.models import Strategy


def load_records(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def accuracy(classifier: RouterClassifier, records: list[dict]) -> float:
    correct = sum(classifier.predict(record["question"])[0] == Strategy(record["expected_strategy"]) for record in records)
    return correct / len(records)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Train and calibrate the dependency-free VAQP route classifier")
    parser.add_argument("--data-dir", type=Path, default=root / "evaluation" / "research_data")
    parser.add_argument("--output", type=Path, default=root / "src" / "vaqp" / "data" / "router_model.json")
    parser.add_argument("--dimensions", type=int, default=2048)
    parser.add_argument("--epochs", type=int, default=28)
    args = parser.parse_args()
    train_path = args.data_dir / "train.jsonl"
    validation_path = args.data_dir / "validation.jsonl"
    train = load_records(train_path)
    validation = load_records(validation_path)
    metadata = {
        "algorithm": "multinomial_logistic_regression_sgd",
        "features": "hashed word 1-2 grams and character 3-5 grams",
        "seed": 763,
        "dimensions": args.dimensions,
        "epochs": args.epochs,
        "train_records": len(train),
        "validation_records": len(validation),
        "train_sha256": hashlib.sha256(train_path.read_bytes()).hexdigest(),
        "validation_sha256": hashlib.sha256(validation_path.read_bytes()).hexdigest(),
    }
    classifier = RouterClassifier.train(train, dimensions=args.dimensions, epochs=args.epochs, metadata=metadata)
    temperature = classifier.calibrate(validation)
    classifier.model.metadata |= {
        "temperature": temperature,
        "train_accuracy": accuracy(classifier, train),
        "validation_accuracy": accuracy(classifier, validation),
    }
    classifier.model.save(args.output)
    print(json.dumps({"model": str(args.output), **classifier.model.metadata}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
