# Ranking methods

For event $j$, forecaster $i$ reports $q_{ij}$ and incurs Brier loss $L_{ij}=(q_{ij}-Y_j)^2$. Write $O_i$ for its observed events and $F_j$ for the participants on event $j$. All estimators return a score $S_i$ with larger values ranked higher. The evaluator compares that order with ascending common-panel risk $R_i$.

| Estimator | Calculation and interpretation | Origin and adaptation |
| --- | --- | --- |
| [Mean Brier](mean_brier.py) | Average $-L_{ij}$ over $O_i$. Different question mixes can change this average. | Standard binary Brier loss, used for the original [ForecastBench](../../../reading/01_forecastbench/forecastbench_paper.pdf) comparison. |
| [Peer Brier](peer_brier.py) | Average peer mean loss minus own loss on each observed event. The event mean includes self. Only events with at least two participants count. | Project baseline inspired by peer-relative scoring. [Metaculus Peer Score](../../../reading/03_peer_score/scores_faq.md) uses log scores. Our Brier adaptation centers each event on its observed participants, so the reference changes when peers enter or retire. |
| [Market-relative Brier](market_relative_brier.py) | Average $(m_j-Y_j)^2-L_{ij}$ over $O_i$, where $m_j$ is the market forecast. Positive values mean the forecaster beat the market on its own event set. | Implements the loss-difference part of [ForecastBench’s market-question adjustment](../../../reading/01_forecastbench/updated_ranking_methodology.pdf), with market weight one and without the common display offset. Requires a complete market series. |
| [Fixed-effects Brier](fixed_effects_brier.py) | Fit $L_{ij}=a_i+b_j+e_{ij}$ by least squares on the observed pairs. Return $S_i=-(\hat a_i+\bar b)$, with $\bar b$ the unweighted mean fitted event effect over observed events. | Adopts the **dataset-question** OLS estimator and normalization from [ForecastBench §2](../../../reading/01_forecastbench/updated_ranking_methodology.pdf). Indirect overlap identifies forecaster contrasts under the additive model. |
| [CollabEval Brier](collabeval.py) | Adjust observed mean Brier loss by a power-tuned difference between full-panel and observed-panel predicted loss. Return its negative. | [Fisch et al.](https://arxiv.org/pdf/2607.05046), Algorithms 1–3. Hold out events across targets together, keeping market losses visible. |

The OLS fit fixes one active forecaster effect at zero. Adding the common event mean makes the reported score independent of that choice. Empty histories receive missing scores. If the active forecasters form multiple disconnected groups, the estimator returns missing scores for the global ranking. With complete overlap all estimators rank forecasters identically.

[FutureEval’s pairwise ridge regression](../../../reading/02_futureeval/model_leaderboard.md) and IRT are candidates for future comparison.

[Compare these methods across the four main settings](../../../README.md#ranking-results). The tuned-market column uses the CollabEval formula with market loss as its only predictor.

**Add a method**

1. Create a module here and subclass `RankingMethod`. Accept `random_state` if you define a constructor. In `fit`, clear the previous result and compute scores from the supplied observations.
2. Store a `RankingResult` in `self._result` and return `self`. Include every forecaster ID, orient scores so higher is better, and return NaN for a forecaster whose score cannot be estimated.
3. Import the class in `registry.py` and add its YAML name to `METHODS`. Add an entry under `methods` in an experiment config, using `parameters` for constructor arguments. Check the scores on a small dataset with a known answer.

The [extension guide](../../../docs/extending.md) includes a class template and a configuration example for comparing two parameter settings.

CollabEval also accepts dense auxiliary forecasters. Specifying a pair of ranked IDs produces an Algorithm 4 loss-gap estimate and interval, using the observed overlap and pair-specific power weights. See the [prospective comparison](../../../docs/experiments.md#prospective-paired-comparisons).
