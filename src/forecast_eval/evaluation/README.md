# Evaluation

A leaderboard assigns forecaster $i$ a score $S_i$ (higher is better). The simulator supplies the target $R_i=J^{-1}\sum_j(q_{ij}-p_j)^2$ (lower is better). We compare orderings and the cost of selecting a winner. Scores from different estimators can have different offsets.

| Output | Calculation for one replicate |
| --- | --- |
| `pairwise_accuracy` | Among pairs with distinct oracle risks, fraction ordered correctly by $S$, awarding half credit for an estimated tie. Undefined if all oracle risks tie. |
| `kendall_tau_b` | Compare $S$ with $-R$. Sum the products of the estimated and oracle pairwise signs, divided by the geometric mean of their counts of untied pairs. Undefined if either count is zero. |
| `best_selection` | Draw a winner $I$ uniformly among the highest-scoring models. Report the fraction of these winners tied for lowest oracle risk. |
| `selection_regret` | Average $R_I-\min_k R_k$ over the same winners. Zero means the choice incurs no additional common-panel risk. |
| `estimate_coverage` | Fraction of the full forecaster population with finite estimated scores. Runtime in seconds is recorded separately. |

For example, if the estimator ties two models with risks 0.0100 and 0.0164 for first place and the former is the unique oracle winner, best selection is 0.5 and regret is 0.0032. This distinguishes choosing the wrong model from how costly that choice is.

Differences of at most $10^{-12}$ count as ties. If any forecaster lacks a finite score, all four ranking metrics are undefined for that replicate. Summaries report valid counts, failures, and partial rankings. For paired comparisons, the runner averages within-replicate differences over jointly valid replicates and reports their sample standard deviation divided by the square root of that count (at least two required). This measures Monte Carlo precision across runs. Uncertainty about a particular leaderboard remains an open research question.

See [ranking results for the four main settings](../../../README.md#ranking-results) for both pairwise accuracy and best selection.

## Implementation

[evaluate.py](evaluate.py) aligns scores and oracle risks by forecaster ID and reports the fraction of forecasters with a finite estimate. [ranking.py](ranking.py) computes pairwise accuracy, Kendall’s tau-b, best-forecaster selection, and selection regret. Higher scores indicate better estimated skill. Lower oracle risk indicates better true skill.

**Add a ranking metric**

1. Add its configuration name to `METRICS` in `ranking.py` and return its value under that name from `ranking_metrics`. Specify how ties affect the value and when it is undefined. The existing partial-ranking path returns `None` for every registered metric.
2. Check a hand-calculated ranking, including a tie or a missing estimate. See the [metric tests](../../../tests/test_methods_metrics.py).
3. Include the name in a YAML config’s `metrics` list. The runner records the value for each replicate and summarizes it across repetitions. Document its interpretation in the [experiment guide](../../../docs/experiments.md).
