# Learned router study

## Research question

Can a calibrated learned router choose among relational queries, graph traversal, semantic retrieval, exact search, hierarchical lookup, and direct response more accurately than heuristic, fixed-route, and prompted-language-model alternatives while controlling latency and route cost?

## Protocol

- Domain: AI reliability and RAG evaluation operations.
- Strategies: SQL, graph, vector, full text, hierarchical, and direct.
- Frozen data: 1,080 training, 240 validation, and 480 held-out questions.
- Leakage control: each split uses distinct surface templates; slot values may recur because they represent the same deployment schema.
- Balance: exactly 80 held-out questions per strategy.
- Reproducibility: fixed seed 763, committed generator, split hashes, training hashes in the model artifact, and deterministic training.

The dataset is generated rather than human-authored. That choice gives exact labels and controlled coverage, but limits external validity. The project therefore reports these results as a controlled routing study—not as universal natural-language understanding.

## Learned router

The classifier is multinomial logistic regression trained with stochastic gradient descent. It uses a stable 2,048-dimensional feature hash over word unigrams/bigrams and character 3–5 grams. Training uses only the training split. A single temperature is selected on the validation split by minimizing negative log likelihood; the held-out split is read only by the final comparison.

The saved model is packaged with the application and is the default planner. Training requires no machine-learning dependency and completes in a few seconds on a laptop.

## Baselines

- `heuristic`: the original auditable keyword router.
- `fixed_sql`, `fixed_vector`, and `fixed_graph`: always choose one retrieval strategy.
- `prompted_language_model`: Qwen2.5-1.5B-Instruct, six in-context examples, greedy decoding, no fine-tuning, run locally with Transformers on CPU.

The prompted-model artifact records the dataset hash, prompt hash, exact model, package versions, platform, per-query output, confidence, and measured latency. Seven of 480 outputs did not contain a permitted label; the evaluator keeps them in the denominator, records them as incorrect, and assigns chance confidence for calibration rather than discarding them.

## Held-out results

| Router | Accuracy | Macro F1 | ECE ↓ | Brier ↓ | Mean routing latency ↓ | Mean route-cost proxy ↓ |
|---|---:|---:|---:|---:|---:|---:|
| Learned calibrated router | **94.2%** | **94.3%** | **0.029** | **0.071** | 0.14 ms | 0.317 |
| Prompted Qwen2.5-1.5B | 63.5% | 57.8% | 0.267 | 0.599 | 446.17 ms | 0.350 |
| Heuristic router | 28.5% | 27.8% | 0.318 | 0.925 | 0.009 ms | 0.236 |
| Fixed SQL | 16.7% | 4.8% | 0.833 | 1.667 | 0 ms | 0.250 |
| Fixed vector | 16.7% | 4.8% | 0.833 | 1.667 | 0 ms | 0.550 |
| Fixed graph | 16.7% | 4.8% | 0.833 | 1.667 | 0 ms | 0.700 |

Latency is routing-only and platform-specific; it excludes downstream database/retrieval execution. The route-cost value is the planner's explicit normalized execution-cost prior, not dollars. The local prompted baseline has zero marginal API spend, while `ChatCompletionsClient` can record provider token counts and configured per-million-token prices for an online rerun.

## Statistical comparisons

All intervals are paired 5,000-sample bootstrap intervals over the same 480 questions. P-values use the exact two-sided McNemar test.

| Learned compared with | Accuracy difference | 95% CI | Exact p-value |
|---|---:|---:|---:|
| Prompted language model | +30.6 points | [+26.0, +35.2] | 2.28×10⁻³³ |
| Heuristic | +65.6 points | [+61.0, +70.0] | 1.45×10⁻⁸⁵ |
| Fixed SQL | +77.5 points | [+73.8, +81.2] | 2.08×10⁻¹¹² |
| Fixed vector | +77.5 points | [+73.8, +81.2] | 2.08×10⁻¹¹² |
| Fixed graph | +77.5 points | [+73.3, +81.7] | 3.36×10⁻⁹⁷ |

The learned, heuristic, and fixed-SQL routers lie on the measured accuracy–latency–normalized-cost Pareto frontier. The learned router is the high-accuracy point; the other two trade substantial accuracy for lower routing latency or selected-route cost.

## Reproduction

```bash
python -m pip install -e '.[dev]'
make research-data
make train-router
make compare-routers
```

The committed prompted-model predictions make the comparison reproducible without downloading model weights. To regenerate them, install the `research` extra and run `evaluation/run_llm_baseline.py` as documented in the README.

## Limitations and next study

- Replace or supplement generated prompts with independently authored and public benchmark questions.
- Freeze an additional cross-domain test set before further feature or template changes.
- Evaluate frontier hosted models with recorded pricing and multiple prompt variants.
- Add semantic answer verification and query-equivalence judgments; the present learned objective optimizes route labels, while the deterministic verifier operates after execution.
- Report repeated hardware-controlled latency measurements if runtime performance becomes a primary research claim.
