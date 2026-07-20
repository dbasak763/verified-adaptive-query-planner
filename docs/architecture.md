# Architecture

## Execution path

1. `LearnedRouter` decomposes a question and emits calibrated, typed `PlanStep` objects; heuristic and structured-LLM planners remain comparison options.
2. `Catalog` confirms that each selected strategy has a registered data source.
3. `QueryEngine` dispatches each step to a connector.
4. Connectors return a result and source-specific `Evidence` records.
5. Failed or empty steps are retried once through the declared fallback route.
6. `Verifier` checks trace identity, plan bounds, execution safety, results, evidence, and provenance before the answer is marked verified.
7. `Metrics` records routes, repairs, pass rate, and latency.

## Trust boundaries

The plan is untrusted, whether it came from a heuristic or an LLM. Enforcement therefore lives below the planner:

- SQL connectors accept one `SELECT`/`WITH` statement, reject comments, stacked statements, mutations, and DDL, and use read-only database connections/transactions.
- Graph traversal is bounded to two hops in the reference connector.
- XML paths use a restricted grammar; XML inputs reject DTD/entity declarations and enforce a size limit.
- XQuery JAR execution uses an argument vector, a timeout, and an isolated temporary directory.
- The XQuery subprocess has query/result size limits and a hard timeout.
- The verifier requires provenance for every route, including direct answers.

The current verifier checks structural correctness. A research extension should add semantic entailment, numerical recomputation, counterexample queries, schema-aware type checks, and evidence-to-claim alignment.

## Connector boundary

Every connector implements:

```python
execute(query, question, source) -> (answer, evidence)
```

This keeps the planner and verifier independent of storage technology. Suggested production replacements:

| Baseline | Production adapter |
|---|---|
| SQLite | PostgreSQL with a read-only role and statement timeout |
| In-memory graph | Neo4j with parameterized Cypher and hop limits |
| Local hashing embeddings | Neural embedding service or pgvector index |
| ElementTree | Existing XQuery processor or a standards-compliant XML engine |
| Offline direct-answer baseline | Configured chat-completions model gateway |

## Runtime profiles

`demo` packages all seed assets and materializes them into a writable runtime directory. It uses SQLite, an in-memory graph, local embeddings, and ElementTree. `production` replaces SQL, graph, and vector execution with PostgreSQL, Neo4j traversal, and a native Neo4j cosine-vector index. Both profiles share the same trace and verification model.

External model access is capability-gated by three environment variables. Tests inject a fake provider at the HTTP boundary, so request construction, response parsing, malformed-response handling, structured planning, fallback, and direct answering are validated without committing credentials.

## Router research implementation

The v2.0 study trains a dependency-free multinomial classifier over stable hashed word and character features, calibrates its confidence on a separate validation split, and evaluates once on a frozen held-out split. Its selected route is still untrusted and must pass through the same connector enforcement and deterministic verifier as every other planner.

The measured system exposes the components of the intended joint utility:

```text
utility = answer_quality - λ1(latency) - λ2(token_cost) - λ3(retrieval_cost)
```

The current classifier optimizes route-label cross entropy; the comparison reports route accuracy, calibration, latency, and selected-route cost separately rather than collapsing them into an arbitrary scalar. A future cost-aware model can train directly against this utility and add semantic verification outcomes as supervision. See [research.md](research.md) for the completed protocol and results.
