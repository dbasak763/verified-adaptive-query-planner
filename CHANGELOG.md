# Changelog

## 2.0.0 — 2026-07-20

- Added a trained multinomial route classifier using stable hashed word and character features.
- Added temperature calibration and packaged the reproducible learned-router artifact as the default planner.
- Added frozen, balanced train/validation/test splits with 1,800 total questions and disjoint template families.
- Added heuristic, fixed-route, and real prompted Qwen2.5-1.5B-Instruct baselines.
- Added macro F1, ECE, Brier score, negative log likelihood, latency, normalized route cost, paired bootstrap intervals, and exact McNemar tests.
- Added committed research reports and a CI job that regenerates data/model artifacts and enforces learned-router accuracy and significance thresholds.
- Expanded automated coverage to 49 tests.

## 1.0.0 — 2026-07-19

- Added verified execution across SQL, graph, vector, full-text, hierarchical, and direct routes.
- Added deterministic grounded synthesis with explicit evidence locators.
- Added structured model-provider planning and direct answering with offline fallback.
- Added PostgreSQL and Neo4j production adapters and Compose deployment.
- Added packaged, non-destructive demo-data initialization.
- Added SQL/XML/XQuery safety limits, repair tracing, readiness, capabilities, and metrics.
- Added Python 3.11–3.13 CI, packaging, container smoke tests, and production-service integration tests.
- Added native Neo4j vector indexing with deterministic 384-dimensional document embeddings.
- Replaced the telecom-style fixture with an AI reliability workload covering evaluation runs, model/data lineage, grounding guides, failure reports, and an artifact registry.
- Expanded automated coverage to 43 tests and the routing benchmark to 26 cases.
