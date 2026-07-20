# Router comparison on the frozen held-out split

Dataset: **480** held-out questions, balanced across six strategies and generated from templates disjoint from training and validation.

| Router | Accuracy | Macro F1 | ECE ↓ | Brier ↓ | Mean latency (ms) ↓ | Route cost ↓ | Router cost (USD) ↓ |
|---|---:|---:|---:|---:|---:|---:|---:|
| learned | 0.942 | 0.943 | 0.029 | 0.071 | 0.1459 | 0.317 | 0.000000 |
| heuristic | 0.285 | 0.278 | 0.318 | 0.925 | 0.0090 | 0.236 | 0.000000 |
| fixed_sql | 0.167 | 0.048 | 0.833 | 1.667 | 0.0000 | 0.250 | 0.000000 |
| fixed_vector | 0.167 | 0.048 | 0.833 | 1.667 | 0.0000 | 0.550 | 0.000000 |
| fixed_graph | 0.167 | 0.048 | 0.833 | 1.667 | 0.0000 | 0.700 | 0.000000 |
| prompted_language_model | 0.635 | 0.578 | 0.267 | 0.599 | 446.1695 | 0.350 | 0.000000 |

Pareto-efficient routers: **learned, heuristic, fixed_sql**.

## Paired significance tests

- Learned vs. heuristic: accuracy difference +0.656, 95% paired-bootstrap CI [+0.610, +0.700], exact McNemar p=1.45e-85.
- Learned vs. fixed_sql: accuracy difference +0.775, 95% paired-bootstrap CI [+0.738, +0.812], exact McNemar p=2.08e-112.
- Learned vs. fixed_vector: accuracy difference +0.775, 95% paired-bootstrap CI [+0.738, +0.812], exact McNemar p=2.08e-112.
- Learned vs. fixed_graph: accuracy difference +0.775, 95% paired-bootstrap CI [+0.733, +0.817], exact McNemar p=3.36e-97.
- Learned vs. prompted_language_model: accuracy difference +0.306, 95% paired-bootstrap CI [+0.260, +0.352], exact McNemar p=2.28e-33.

## Interpretation boundaries

The split is frozen, balanced, and template-disjoint, but generated from a documented AI-reliability domain grammar. Results establish controlled routing behavior, not broad natural-language generalization. Router latency excludes downstream query execution. Normalized route cost is an explicit planning proxy; only the prompted-model baseline can incur measured inference spend.
