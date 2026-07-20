# Evaluation

## System validation

Run:

```bash
make test
make coverage
make evaluate
```

The v2.0 suite contains 49 tests and a separate 26-question executable benchmark. CI repeats unit/integration tests on Python 3.11, 3.12, and 3.13, builds the wheel and read-only container, exercises PostgreSQL and Neo4j service containers, and builds the original `xquery-processor` repository before invoking the real JAR adapter.

The 26-case benchmark requires 100% route accuracy and 100% verification pass rate. It verifies that reference queries can actually be compiled, executed, repaired, attributed, and serialized. It is intentionally distinct from the larger router-only experiment.

## Router research evaluation

The research protocol uses 1,080 training, 240 validation, and 480 held-out questions. The test split is balanced across all six strategies, template families are disjoint across splits, and every file is frozen by SHA-256 in `evaluation/research_data/manifest.json`.

`evaluation/compare_routers.py` measures accuracy, macro F1, confidence calibration, Brier score, negative log likelihood, router latency, normalized selected-route cost, paired bootstrap confidence intervals, and exact McNemar significance tests. Full results and interpretation boundaries are in [research.md](research.md).

## Scope boundaries

The research records are generated from a documented AI-reliability domain grammar. This provides controlled labels, balanced classes, and leakage-resistant template splits, but it does not establish cross-domain generalization or production answer quality. The committed Qwen comparison is a compact local prompted baseline, not a claim about all proprietary or frontier models.

The bundled AI-reliability records and scores are fictional fixtures, not reported results for named public models. See [dataset.md](dataset.md) for provenance and public-data extension points.
