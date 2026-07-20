# Verified Adaptive Query Planner

[![CI](https://github.com/dbasak763/verified-adaptive-query-planner/actions/workflows/ci.yml/badge.svg)](https://github.com/dbasak763/verified-adaptive-query-planner/actions/workflows/ci.yml)

A research-oriented AI system that plans, executes, verifies, and repairs natural-language queries across relational, graph, document, and hierarchical data. Its reference workload is an AI reliability lab investigating groundedness regressions, evaluation cost, model/data lineage, and artifact provenance.

The project modernizes the ideas in [`dbasak763/xquery-processor`](https://github.com/dbasak763/xquery-processor): query parsing and execution remain important, but XML becomes one tool in a heterogeneous, confidence-aware plan rather than the product boundary.

## Why this project exists

Ordinary RAG systems commit to one retrieval strategy. Real analytical questions do not. A benchmark aggregation belongs in SQL; model and dataset lineage belongs in a graph; an evaluation failure may need semantic retrieval; an artifact registry belongs in XML/JSON; and a general question may need no retrieval at all.

This project makes that choice explicit and measurable:

```text
question -> decompose -> route -> compile -> execute -> verify -> repair -> answer
                         |          |           |
                    cost/conf.   provenance   deterministic checks
```

## Implemented system

- Six routes: read-only SQL, graph traversal, semantic retrieval, full-text retrieval, hierarchical XML, and direct response
- Auditable offline planner plus an optional structured LLM planner with validated JSON output and automatic fallback
- Multi-step question decomposition
- Per-step confidence, estimated cost, rationale, and fallback strategy
- Execution-guided fallback when a route errors or returns no result
- Verification of trace integrity, bounded plan values, non-empty results, evidence coverage, provenance, and SQL read-only constraints
- Reproducible local feature embeddings and full-text retrieval with separate ranking paths
- SQLite/in-memory demo adapters and PostgreSQL/Neo4j production adapters, including a native Neo4j cosine-vector index
- Adapter for the executable JAR produced by the original XQuery processor
- JSON CLI, dependency-free HTTP API, health check, and Prometheus metrics
- Packaged demo data that is materialized without overwriting user changes
- A 26-case routing benchmark and CI across Python 3.11–3.13, wheel builds, container builds, and container smoke tests

The default profile is self-contained and dependency-free. The production profile switches structured and graph execution to PostgreSQL and Neo4j while keeping the same planner, evidence, repair, and verification contracts.

## Quick start

Requires Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .

vaqp query "What is the average faithfulness score by model family?"
vaqp query "Which model was produced by pipeline-rag-eval?"
vaqp query "Count evaluation runs by benchmark and then find the guide for grounding recovery"
```

Run the evaluation:

```bash
PYTHONPATH=src python evaluation/run.py
```

Run the API:

```bash
vaqp --data-dir .runtime serve --host 0.0.0.0 --port 8080
curl -s http://localhost:8080/query \
  -H 'content-type: application/json' \
  -d '{"question":"Find the exact evaluation code EVAL-217"}'
curl -s http://localhost:8080/metrics
```

## Optional LLM planner

The LLM planner calls any endpoint implementing the chat-completions request/response shape, enforces a JSON plan contract, validates strategies and bounds, and automatically falls back to the deterministic planner if the provider is unavailable or produces an invalid plan. The same configured provider supplies direct answers; without it, a small offline knowledge base makes the demo route deterministic and testable.

```bash
export VAQP_LLM_BASE_URL="https://your-provider.example/v1"
export VAQP_LLM_API_KEY="..."
export VAQP_LLM_MODEL="your-model"
vaqp --planner llm query "Which model depends on dataset-support-v2 and what grounding guide should I use?"
```

Provider-generated SQL still passes through the connector's read-only enforcement.

## Containers

Run the complete self-contained profile:

```bash
docker compose up --build
curl -s http://localhost:8080/readyz
```

The container runs as a non-root user on a read-only filesystem. `/data` and `/tmp` are explicit writable `tmpfs` mounts.

Run with real PostgreSQL and Neo4j services (including Neo4j vector indexing):

```bash
docker compose -f compose.production.yaml up --build
```

The application waits for both databases, initializes the PostgreSQL evaluation-runs table, and idempotently seeds the Neo4j lineage graph before traversal.

## Reuse the XQuery processor

Build the original repository with `./build.sh`, then register a hierarchical `Source` whose configuration contains both the XML `path` and the built `jar` path. `QueryEngine` automatically selects `XQueryJarConnector` and invokes the JAR without a shell. The default demo uses the dependency-free XML adapter so it works in CI.

```python
catalog.register(Source(
    "legacy-xml", Strategy.HIERARCHICAL, "XML corpus",
    {"path": "/data/library.xml", "jar": "/opt/xquery-processor.jar"},
))
```

## Architecture

See [docs/architecture.md](docs/architecture.md) for component boundaries, verification logic, and the production roadmap.

## Evaluation

`evaluation/questions.jsonl` covers all six strategies with 26 representative prompts. `evaluation/run.py` reports routing accuracy, verification pass rate, and mean end-to-end latency, and accepts minimum thresholds for CI. It remains a routing/system benchmark—not evidence of general model quality.

See [docs/evaluation.md](docs/evaluation.md) for the measured v1.0 baseline, coverage boundaries, and instructions for adding a research-grade dataset.

The bundled AI-reliability fixture is deliberately small and generated, so the repository never presents invented scores as public benchmark results. Its entities and evaluation dimensions follow public-system patterns documented in [docs/dataset.md](docs/dataset.md), with a clear path for importing held-out benchmark data.

## Development

```bash
python -m pip install -e '.[dev]'
pytest -q
make coverage
make evaluate
python -m build
```

Test coverage includes routing, execution, repair, provenance, semantic and lexical retrieval, SQL/XML safety, provider request/response handling, XQuery process isolation, HTTP endpoints, production adapter selection, demo-data preservation, and deployment configuration.

## License

MIT
