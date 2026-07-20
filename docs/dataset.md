# AI reliability reference dataset

## Problem

Teams shipping retrieval-augmented and agentic systems need to connect numerical evaluation results with model lineage, dataset versions, failure reports, and deployed artifacts. Those facts rarely live in one storage model. The reference workload therefore asks one planner to choose among relational aggregation, graph traversal, semantic retrieval, exact search, and hierarchical lookup while retaining evidence for every answer.

## Checked-in fixture

The repository packages a small, generated dataset for deterministic offline tests:

- `evaluations` contains model family, benchmark, faithfulness, groundedness, and token-cost fields.
- `graph.json` links versioned datasets, evaluation pipelines, models, suites, and reports.
- `documents.json` contains grounding, cost, and embedding-regression guidance plus a precise failure code.
- `inventory.xml` is a nested artifact registry with format, runtime, and numerical precision.

Names and scores in the fixture are fictional. They must not be cited as results for a public model or benchmark.

The router study adds a separate generated corpus under `evaluation/research_data`: 1,080 training, 240 validation, and 480 held-out questions balanced across six strategies. The generator uses distinct template families for each split, a fixed seed, and a manifest containing SHA-256 hashes. Repeated entity and metric names represent shared schema vocabulary rather than duplicated surface templates.

## Why this schema is realistic

The workload follows the multi-metric evaluation approach used by Stanford HELM, the reproducible result/leaderboard structure documented by Hugging Face, and the groundedness/hallucination problem represented by RAGTruth:

- [Stanford HELM](https://crfm.stanford.edu/helm/latest/) evaluates models across scenarios and multiple quality dimensions.
- [Hugging Face leaderboard data](https://huggingface.co/docs/hub/leaderboard-data-guide) exposes structured benchmark result entries and supports aggregated leaderboard datasets.
- [RAGTruth](https://github.com/ParticleMedia/RAGTruth) provides a public hallucination corpus for retrieval-augmented generation.

## External-validity extension

Keep the generated fixture for controlled tests, then add an importer that snapshots a licensed public dataset with source URL, revision, checksum, retrieval date, and field mapping. Freeze an independently authored cross-domain held-out split before further router training or prompt iteration. Evaluate route accuracy and calibration alongside execution success, evidence precision/recall, answer quality, cost, and end-to-end latency.
