from __future__ import annotations

import hashlib
import json
import math
import random
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .catalog import Catalog
from .models import PlanStep, QueryPlan, Strategy
from .planner import HeuristicPlanner


def _softmax(values: list[float], temperature: float = 1.0) -> list[float]:
    scaled = [value / max(temperature, 1e-6) for value in values]
    peak = max(scaled)
    exponentials = [math.exp(value - peak) for value in scaled]
    total = sum(exponentials)
    return [value / total for value in exponentials]


@dataclass
class RouterModel:
    labels: tuple[Strategy, ...]
    dimensions: int
    weights: list[list[float]]
    biases: list[float]
    temperature: float = 1.0
    metadata: dict | None = None

    def to_dict(self) -> dict:
        return {
            "schema_version": 1,
            "labels": [label.value for label in self.labels],
            "dimensions": self.dimensions,
            "weights": [[round(value, 8) for value in row] for row in self.weights],
            "biases": [round(value, 8) for value in self.biases],
            "temperature": round(self.temperature, 8),
            "metadata": self.metadata or {},
        }

    @classmethod
    def from_dict(cls, data: dict) -> RouterModel:
        if data.get("schema_version") != 1:
            raise ValueError("unsupported learned-router model schema")
        labels = tuple(Strategy(value) for value in data["labels"])
        dimensions = int(data["dimensions"])
        weights = [[float(value) for value in row] for row in data["weights"]]
        biases = [float(value) for value in data["biases"]]
        if len(weights) != len(labels) or len(biases) != len(labels) or any(len(row) != dimensions for row in weights):
            raise ValueError("invalid learned-router model dimensions")
        return cls(labels, dimensions, weights, biases, float(data.get("temperature", 1.0)), dict(data.get("metadata", {})))

    @classmethod
    def load(cls, path: Path) -> RouterModel:
        return cls.from_dict(json.loads(path.read_text()))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), separators=(",", ":")) + "\n")


class RouterClassifier:
    """Dependency-free multinomial router using stable hashed sparse features."""

    def __init__(self, model: RouterModel) -> None:
        self.model = model

    @staticmethod
    def features(text: str, dimensions: int) -> dict[int, float]:
        normalized = " ".join(re.findall(r"[a-z0-9_.-]+", text.lower()))
        words = normalized.split()
        raw = words + [f"w2:{left}_{right}" for left, right in zip(words, words[1:], strict=False)]
        padded = f" {normalized} "
        for size in (3, 4, 5):
            raw.extend(f"c{size}:{padded[index:index + size]}" for index in range(max(0, len(padded) - size + 1)))
        counts: Counter[int] = Counter()
        for feature in raw:
            digest = hashlib.blake2b(feature.encode(), digest_size=8, person=b"vaqp-v1").digest()
            counts[int.from_bytes(digest) % dimensions] += 1
        norm = math.sqrt(sum(value * value for value in counts.values())) or 1.0
        return {index: value / norm for index, value in counts.items()}

    def logits(self, text: str) -> list[float]:
        features = self.features(text, self.model.dimensions)
        return [bias + sum(row[index] * value for index, value in features.items()) for row, bias in zip(self.model.weights, self.model.biases, strict=True)]

    def probabilities(self, text: str) -> dict[Strategy, float]:
        values = _softmax(self.logits(text), self.model.temperature)
        return dict(zip(self.model.labels, values, strict=True))

    def predict(self, text: str) -> tuple[Strategy, float, dict[Strategy, float]]:
        probabilities = self.probabilities(text)
        strategy = max(probabilities, key=probabilities.get)
        return strategy, probabilities[strategy], probabilities

    @classmethod
    def train(
        cls,
        records: list[dict],
        *,
        dimensions: int = 2048,
        epochs: int = 28,
        learning_rate: float = 0.24,
        l2: float = 1e-5,
        seed: int = 763,
        metadata: dict | None = None,
    ) -> RouterClassifier:
        labels = tuple(Strategy)
        label_index = {label: index for index, label in enumerate(labels)}
        weights = [[0.0] * dimensions for _ in labels]
        biases = [0.0] * len(labels)
        examples = [(cls.features(record["question"], dimensions), label_index[Strategy(record["expected_strategy"])]) for record in records]
        rng = random.Random(seed)
        order = list(range(len(examples)))
        for epoch in range(epochs):
            rng.shuffle(order)
            rate = learning_rate / (1.0 + 0.08 * epoch)
            for position in order:
                features, expected = examples[position]
                logits = [bias + sum(row[index] * value for index, value in features.items()) for row, bias in zip(weights, biases, strict=True)]
                probabilities = _softmax(logits)
                for label, probability in enumerate(probabilities):
                    error = (1.0 if label == expected else 0.0) - probability
                    biases[label] += rate * error
                    row = weights[label]
                    for index, value in features.items():
                        row[index] += rate * (error * value - l2 * row[index])
        return cls(RouterModel(labels, dimensions, weights, biases, metadata=metadata))

    def calibrate(self, validation_records: list[dict]) -> float:
        label_index = {label: index for index, label in enumerate(self.model.labels)}
        examples = [(self.logits(record["question"]), label_index[Strategy(record["expected_strategy"])]) for record in validation_records]

        def negative_log_likelihood(temperature: float) -> float:
            return -sum(math.log(max(_softmax(logits, temperature)[expected], 1e-12)) for logits, expected in examples) / len(examples)

        candidates = [0.2 + index * 0.02 for index in range(141)]
        self.model.temperature = min(candidates, key=negative_log_likelihood)
        return self.model.temperature


class LearnedRouter:
    """Planner backed by a trained, calibrated route classifier."""

    name = "learned-hash-softmax-v1"

    def __init__(self, classifier: RouterClassifier) -> None:
        self.classifier = classifier

    @classmethod
    def from_path(cls, path: Path) -> LearnedRouter:
        return cls(RouterClassifier(RouterModel.load(path)))

    @classmethod
    def packaged(cls) -> LearnedRouter:
        return cls.from_path(Path(__file__).with_name("data") / "router_model.json")

    def plan(self, question: str, catalog: Catalog) -> QueryPlan:
        parts = HeuristicPlanner.decompose(question)
        steps = tuple(self._route(part, index, catalog) for index, part in enumerate(parts, 1))
        return QueryPlan(question, steps, planner=self.name)

    def _route(self, question: str, index: int, catalog: Catalog) -> PlanStep:
        probabilities = self.classifier.probabilities(question)
        available = {strategy: probability for strategy, probability in probabilities.items() if strategy in catalog.strategies}
        if not available:
            raise ValueError("catalog has no strategy supported by the learned router")
        total = sum(available.values()) or 1.0
        normalized = {strategy: probability / total for strategy, probability in available.items()}
        strategy = max(normalized, key=normalized.get)
        confidence = normalized[strategy]
        return PlanStep(
            id=f"step-{index}",
            question=question,
            strategy=strategy,
            query=HeuristicPlanner.compile(question, strategy),
            confidence=confidence,
            estimated_cost=HeuristicPlanner.cost(strategy),
            rationale=f"calibrated learned-router probability {confidence:.3f}",
            fallback=HeuristicPlanner.fallback(strategy, catalog),
        )
