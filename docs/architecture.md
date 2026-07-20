# Architecture

## Execution path

1. `Planner` decomposes a question and emits typed `PlanStep` objects.
2. `Catalog` confirms that each selected strategy has a registered data source.
3. `QueryEngine` dispatches each step to a connector.
4. Connectors return a result and source-specific `Evidence` records.
5. Failed or empty steps are retried once through the declared fallback route.
6. `Verifier` checks the execution trace before the answer is marked verified.
7. `Metrics` records routes, repairs, pass rate, and latency.

## Trust boundaries

The plan is untrusted, whether it came from a heuristic or an LLM. Enforcement therefore lives below the planner:

- SQL connector accepts only `SELECT` and `WITH` and rejects mutation/DDL tokens.
- Graph traversal is bounded to two hops in the reference connector.
- XML paths reject parent and absolute traversal in the reference connector.
- XQuery JAR execution uses an argument vector, a timeout, and an isolated temporary directory.
- The verifier requires provenance for every retrieval-backed result.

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
| Token overlap | Hybrid BM25 + vector retrieval with reranking |
| ElementTree | Existing XQuery processor or a standards-compliant XML engine |
| Direct stub | Model gateway with response citations and cost accounting |

## Research roadmap

The intended thesis experiment is joint routing and verification:

```text
utility = answer_quality - λ1(latency) - λ2(token_cost) - λ3(retrieval_cost)
```

Compare the heuristic router, prompted LLM router, supervised router, and cost-aware router. Report route accuracy, end-to-end answer quality, execution success, verification precision/recall, calibration error, latency, token cost, and retrieval cost. Ablate fallback repair and each verifier check.

