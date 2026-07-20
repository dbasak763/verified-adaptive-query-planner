from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

SEED = 763
COUNTS = {"train": 180, "validation": 40, "test": 80}

SLOTS = {
    "metric": ["faithfulness", "groundedness", "citation precision", "answer correctness", "judge agreement", "token cost"],
    "dimension": ["model family", "benchmark", "evaluation suite", "release", "judge model", "corpus version"],
    "entity": ["dataset-support-v2", "pipeline-rag-eval", "model-router-v1", "suite-grounding", "report-release-12", "embedder-e5-small"],
    "document": ["grounding recovery", "citation regression", "embedding drift", "judge disagreement", "cost optimization", "index rollback"],
    "code": ["EVAL-217", "JUDGE-042", "INDEX-119", "CITE-308", "COST-511", "DRIFT-204"],
    "literal": ["refreshed index", "missing corpus chunk", "deterministic judge input", "citation manifest", "frozen relevance suite", "ranking disagreement"],
    "runtime": ["python311", "java17", "onnxruntime", "cuda12", "cpu-avx2", "tensorrt10"],
    "format": ["onnx", "safetensors", "torchscript", "openvino", "gguf", "tensorrt"],
    "topic": [
        "query planning", "retrieval augmented generation", "confidence calibration", "semantic search", "vector embeddings", "language models",
        "cross entropy", "gradient descent", "knowledge graphs", "database indexes", "precision and recall", "classification", "overfitting",
        "regularization", "hash joins", "transaction isolation", "cosine similarity", "model evaluation", "provenance", "feature hashing",
        "temperature scaling", "evidence grounding", "inference", "training", "validation data", "held-out testing", "Brier score",
        "expected calibration error", "McNemar's test", "statistical significance",
    ],
    "context": [
        "for release candidate 12", "in the offline evaluation lab", "for the nightly regression", "before model promotion",
        "for the latest benchmark cycle", "in the reproducibility audit", "for the research report", "during release review",
        "for the held-out study", "in the quality gate", "for the current experiment", "during evaluation triage",
    ],
}

TEMPLATES = {
    "train": {
        "sql": [
            "Calculate the average {metric} for every {dimension}", "Count evaluation runs grouped by {dimension}",
            "Compare {metric} across each {dimension}", "Return the highest {metric} by {dimension}",
            "Summarize benchmark results for every {dimension}", "Aggregate mean {metric} per {dimension}",
        ],
        "graph": [
            "Trace the dependency path from {entity}", "Which nodes depend on {entity}", "Show the lineage around {entity}",
            "What is upstream of {entity}", "What is downstream from {entity}", "Which model was produced by {entity}",
            "Show provenance for {entity}", "Find the origin and consumers of {entity}",
        ],
        "vector": [
            "Find a semantically similar guide about {document}", "Explain the recommended remediation for {document}",
            "Retrieve guidance related to {document}", "Which report best explains {document}",
            "Find conceptual matches for {document}", "How should the team recover from {document}",
        ],
        "full_text": [
            "Find the exact evaluation code {code}", "Locate a message containing {code}", "Search for the phrase {literal}",
            "Return documents with the literal text {literal}", "Look up error code {code} verbatim", "Exact-match search for {literal}",
            "Find a record that mentions {code}", "Locate an occurrence of {code}",
        ],
        "hierarchical": [
            "Which registry artifacts use runtime {runtime}", "List XML artifacts with format {format}", "Show nested registry entries for {runtime}",
            "Read artifact metadata from the XML registry", "Filter hierarchical artifacts by format {format}", "Inspect precision fields in the artifact registry",
            "Enumerate artifact tree entries for {runtime}", "Read nested deployment metadata for format {format}",
        ],
        "direct": [
            "Define {topic}", "What is {topic}", "Explain {topic} without using project data", "Give a concise definition of {topic}",
            "In general terms, describe {topic}", "What does {topic} mean",
        ],
    },
    "validation": {
        "sql": [
            "Produce a mean {metric} breakdown by {dimension}", "How many runs belong to each {dimension}",
            "Rank {dimension} values using {metric}", "Give grouped statistics for {metric} and {dimension}",
        ],
        "graph": [
            "Follow model provenance starting at {entity}", "Find ancestors and descendants of {entity}",
            "Map relationships connected with {entity}", "Which assets consume or produce {entity}",
        ],
        "vector": [
            "Retrieve the most relevant advice for {document}", "Find meaning-based matches about {document}",
            "Surface a related evaluation note for {document}", "Recommend recovery guidance for {document}",
        ],
        "full_text": [
            "Search verbatim for {code}", "Locate the literal sequence {literal}", "Which record mentions {code}", "Match the words {literal} exactly",
        ],
        "hierarchical": [
            "Enumerate registry entries targeting {runtime}", "Find {format} assets inside the XML tree",
            "Read nested artifact properties for {format}", "Query the registry hierarchy for runtime {runtime}",
        ],
        "direct": [
            "Provide general background on {topic}", "Answer from general knowledge: what is {topic}",
            "Describe the concept of {topic}", "Teach me the basics of {topic}",
        ],
    },
    "test": {
        "sql": [
            "Give me the mean {metric} split across {dimension}", "Tabulate run totals for each {dimension}",
            "Contrast {dimension} groups on {metric}", "Compute a grouped {metric} summary", "Order {dimension} by its {metric} result",
        ],
        "graph": [
            "Walk the provenance chain beginning with {entity}", "Reveal everything that consumes {entity}",
            "Map the lineage neighborhood of {entity}", "Where does {entity} come from and what uses it", "Follow dependencies surrounding {entity}",
        ],
        "vector": [
            "Surface meaningfully related material on {document}", "What guidance addresses {document}",
            "Retrieve the closest evaluation narrative to {document}", "Find conceptually relevant recovery notes for {document}",
            "Which guidance document discusses {document}",
        ],
        "full_text": [
            "Locate {code} as a literal token", "Return the record that mentions {code}", "Search verbatim for the words {literal}",
            "Match the literal string {literal}", "Find an occurrence of {code}",
        ],
        "hierarchical": [
            "Enumerate tree entries compatible with {runtime}", "Select {format} records from the artifact tree",
            "Read nested deployment metadata for {runtime}", "Which registered binaries have {format} packaging", "Inspect hierarchical model assets targeting {runtime}",
        ],
        "direct": [
            "Briefly teach me about {topic}", "Using general knowledge, explain {topic}", "Give an overview of {topic}",
            "Help me understand {topic}", "State the meaning of {topic}",
        ],
    },
}


def fill(template: str, rng: random.Random) -> str:
    values = {name: rng.choice(options) for name, options in SLOTS.items()}
    return f"{template.format(**values)} {values['context']}"


def build_split(split: str, count_per_strategy: int) -> list[dict]:
    rng = random.Random(f"{SEED}:{split}")
    records = []
    for strategy, templates in TEMPLATES[split].items():
        seen = set()
        attempts = 0
        while len(seen) < count_per_strategy:
            template_index = attempts % len(templates)
            question = fill(templates[template_index], rng)
            attempts += 1
            if question in seen:
                continue
            seen.add(question)
            records.append(
                {
                    "id": f"{split}-{strategy}-{len(seen):04d}",
                    "split": split,
                    "question": question,
                    "expected_strategy": strategy,
                    "template_id": f"{split}-{strategy}-{template_index + 1}",
                }
            )
        if attempts > count_per_strategy * 100:
            raise RuntimeError(f"could not generate enough unique {split}/{strategy} questions")
    rng.shuffle(records)
    return records


def main() -> None:
    root = Path(__file__).resolve().parent / "research_data"
    root.mkdir(parents=True, exist_ok=True)
    manifest = {"schema_version": 1, "seed": SEED, "splits": {}, "template_disjoint": True}
    for split, count in COUNTS.items():
        records = build_split(split, count)
        content = "".join(json.dumps(record, sort_keys=True) + "\n" for record in records)
        destination = root / f"{split}.jsonl"
        destination.write_text(content)
        manifest["splits"][split] = {
            "records": len(records),
            "per_strategy": count,
            "sha256": hashlib.sha256(content.encode()).hexdigest(),
        }
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
