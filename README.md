# Verified Adaptive Query Planner

A research-oriented AI system that plans, executes, verifies, and repairs natural-language queries across relational, graph, document, and hierarchical data.

The project modernizes the ideas in [`dbasak763/xquery-processor`](https://github.com/dbasak763/xquery-processor): query parsing and execution remain important, but XML becomes one tool in a heterogeneous, confidence-aware plan rather than the product boundary.

## Why this project exists

Ordinary RAG systems commit to one retrieval strategy. Real analytical questions do not. A metric aggregation belongs in SQL; a dependency path belongs in a graph; an incident explanation may need semantic retrieval; nested inventory belongs in XML/JSON; and a general question may need no retrieval at all.

This project makes that choice explicit and measurable:

```text
question -> decompose -> route -> compile -> execute -> verify -> repair -> answer
                         |          |           |
                    cost/conf.   provenance   deterministic checks
```

## Implemented MVP

- Six routes: read-only SQL, graph traversal, semantic retrieval, full-text retrieval, hierarchical XML, and direct response
- Auditable heuristic planner plus an optional structured LLM planner
- Multi-step question decomposition
- Per-step confidence, estimated cost, rationale, and fallback strategy
- Execution-guided fallback when a route errors or returns no result
- Verification of execution completeness, non-empty results, evidence coverage, provenance, and SQL read-only constraints
- SQLite, in-memory graph, lightweight hybrid document, and safe XML adapters
- Adapter for the executable JAR produced by the original XQuery processor
- JSON CLI, dependency-free HTTP API, health check, and Prometheus metrics
- Reproducible evaluation dataset and CI

The local retriever and graph engine are deliberately dependency-free baselines. The connector interfaces are the replacement points for PostgreSQL/pgvector, Neo4j, and production embedding services.

## Quick start

Requires Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .

vaqp query "What is the average signal quality by region?"
vaqp query "Which devices are connected to tower-7?"
vaqp query "Count measurements by region and then find the runbook for degradation"
```

Run the evaluation:

```bash
PYTHONPATH=src python evaluation/run.py
```

Run the API:

```bash
vaqp serve --host 0.0.0.0 --port 8080
curl -s http://localhost:8080/query \
  -H 'content-type: application/json' \
  -d '{"question":"Find the exact error code RAN-204"}'
curl -s http://localhost:8080/metrics
```

## Optional LLM planner

The LLM planner calls any endpoint implementing the chat-completions request/response shape, enforces a JSON plan contract, validates strategies and bounds, and automatically falls back to the deterministic planner if the provider is unavailable or produces an invalid plan.

```bash
export VAQP_LLM_BASE_URL="https://your-provider.example/v1"
export VAQP_LLM_API_KEY="..."
export VAQP_LLM_MODEL="your-model"
vaqp --planner llm query "Which region is degraded and what runbook should I use?"
```

Provider-generated SQL still passes through the connector's read-only enforcement.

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

`evaluation/questions.jsonl` is a small smoke benchmark covering every strategy. `evaluation/run.py` reports routing accuracy, verification pass rate, and mean end-to-end latency. It is intentionally easy to extend with answer-quality judgments, token cost, execution cost, calibration error, and Pareto-frontier experiments.

## Development

```bash
python -m pip install -e '.[dev]'
pytest -q
```

## License

MIT

