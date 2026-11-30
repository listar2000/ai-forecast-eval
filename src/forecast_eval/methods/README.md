# Ranking methods

[base.py](base.py) defines `RankingMethod.fit(data)` and `result()`. [registry.py](registry.py) maps the names used in experiment YAML to method classes. The three baselines use [mean Brier loss](mean_brier.py), [loss relative to peers](peer_brier.py), or [loss relative to the market](market_relative_brier.py). They share the observed-loss averaging helper in [_utils.py](_utils.py).

The staggered example also runs [fixed_effects_brier](fixed_effects_brier.py).
It jointly fits forecaster and event effects to observed Brier losses, returning
negative adjusted loss on the uniform observed-event reference. A chain of
shared questions can identify differences between forecasters who never met.
Empty histories receive missing scores. Multiple observed components yield
missing scores for the whole leaderboard because their relative levels are
unidentified. See [ForecastBench §2](../../../reading/01_forecastbench/updated_ranking_methodology.pdf)
for the dataset-question estimator. The separate market adjustment is outside
this estimator.

**Add a method**

1. Create a module here and subclass `RankingMethod`. Accept `random_state` if you define a constructor. In `fit`, clear the previous result and compute scores from the supplied observations.
2. Store a `RankingResult` in `self._result` and return `self`. Include every forecaster ID, orient scores so higher is better, and return NaN for a forecaster whose score cannot be estimated.
3. Import the class in `registry.py` and add its YAML name to `METHODS`. Add an entry under `methods` in an experiment config, using `parameters` for constructor arguments. Check the scores on a small dataset with a known answer.

The [extension guide](../../../docs/extending.md) includes a class template and a configuration example for comparing two parameter settings.
