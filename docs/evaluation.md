# Evaluation

## Reproducible v1.0 baseline

Run:

```bash
make test
make coverage
make evaluate
```

The checked-in v1.0 suite contains 43 tests and a 26-question routing benchmark. On Python 3.12 in the development environment it produced:

- 43/43 tests passing
- 90% line coverage
- 100% routing accuracy on the curated benchmark
- 100% verification pass rate on the curated benchmark

CI repeats the tests on Python 3.11, 3.12, and 3.13. Separate jobs build/install the wheel, start the read-only demo container, exercise the production adapters against PostgreSQL and Neo4j service containers, and build the original `xquery-processor` repository before running the real JAR adapter.

## What these numbers establish

The results demonstrate that the reference routes, safety controls, repair path, provider boundary, evidence trace, package assets, API, and adapter contracts behave as specified for the checked-in cases. The benchmark is deterministic and catches regressions in routing behavior.

The bundled records are a generated AI-reliability fixture, not reported results for any named public model. This keeps offline tests deterministic and avoids presenting fabricated benchmark claims. See [dataset.md](dataset.md) for provenance and public-data extension points.

They do not establish general question-answering quality, cross-domain generalization, LLM reliability, causal correctness, or superiority over another retrieval system.

## Thesis-grade extension

Create separate development and held-out test splits with hundreds of questions, multiple schemas and corpora, human-reviewed answers, route labels, evidence labels, and query-equivalence judgments. Report confidence calibration, route confusion matrices, evidence precision/recall, execution success, answer quality, latency, token cost, and retrieval cost. Freeze the held-out split before training or prompt iteration.
