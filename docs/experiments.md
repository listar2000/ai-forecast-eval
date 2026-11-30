# Running experiments

From the repository root, use `uv sync --locked` to install the package and development tools from `uv.lock`. After changing dependencies in `pyproject.toml`, run `uv lock` and include the updated lockfile with the change.

```bash
uv run forecast-eval configs/core/mcar.yaml --output runs/random_run
uv run python scripts/validate_simulations.py --output runs/new_validation
```

Choose a fresh output directory for each run. The CLI exits with status 0 for complete rankings, 1 for a failed fit or partial ranking, and 2 for invalid input. Ties can leave a metric undefined even when the ranking is complete.

## Four main simulations

Each simulated benchmark has **30 ranked forecasters and 1,000 binary events**. Fifteen specialize in each of two topics. There are 500 questions per topic, shuffled into the same sequence for all four settings. Every forecaster is more accurate on their own topic, and some lose more accuracy than others outside it. The same market forecast is available on every event. Within a replicate, the only change across settings is which forecasts become visible.

| Setting | Who forecasts on each event? |
| --- | --- |
| [Everyone answers](../configs/core/complete.yaml) | All 30 forecasters report on all 1,000 events. This measures ranking error from finite outcomes alone, given the forecasts. |
| [Completely missing at random](../configs/core/mcar.yaml) | Flip an independent fair coin for each forecaster–event pair. |
| [Clustered by topic](../configs/core/clustered.yaml) | A specialist answers 80% of questions in their stronger topic and 20% in the other, in expectation. The cross-topic reports connect the groups. |
| [Confidence-based abstention](../configs/core/abstention.yaml) | Randomly choose 15 forecasters to withhold private forecasts strictly between 35% and 65%. The other 15 answer by fair coin. Everyone forms their forecast before the outcome is known. |

Run the four YAMLs from the repository root. Each must use a fresh output directory.

```bash
mkdir -p runs/core
for setting in complete mcar clustered abstention; do
  OPENBLAS_NUM_THREADS=1 uv run forecast-eval "configs/core/$setting.yaml" --output "runs/core/$setting"
done
uv run python scripts/summarize_core.py runs/core
```

The output reproduces the [two ranking tables](../README.md#ranking-results). Within each setting, all six methods receive the same observed forecasts and outcomes. The market is available to methods that use it. The tuned market control is a variant of CollabEval. The mean reporting rates were 100.00%, 49.99%, 50.02%, and 49.98% respectively. Probabilities are uniform on [0.2, 0.8]; forecast errors have independent random signs. The oracle averages squared probability error over all 1,000 potential forecasts per model. See the [research design](../reading/participation-design.md) for the exact error profiles, sampling assumptions, and derivation of matched coverage.

## Included methods

- **CollabEval Brier:** use cross-fitted loss predictions to estimate how the observed questions differ from the full panel. The tuned-market comparator uses the market alone for this adjustment.
- **Fixed-effects Brier:** jointly fit forecaster and question effects to the observed losses. The score is the negative fitted loss averaged over observed questions. A disconnected overlap graph cannot support a common ranking.
- **Mean Brier:** negative average observed Brier loss.
- **Brier peer adjustment:** negative average of Brier loss minus the event's mean loss over observed forecasters, including self. Events with fewer than two participants are excluded. This deliberately simple baseline is not Metaculus's log-based Peer Score and does not solve shifting participant composition or disconnected comparison groups.
- **Market-relative Brier:** negative average loss difference against the market on the same observed events. Requires the complete market anchor. An imperfect market can introduce additional noise.

All returned scores are higher-is-better. Their numeric values are not assumed to share a skill scale. Under complete overlap the implemented methods differ only by a constant offset, so they must produce the same ranking.

## Metrics and failures

- **Pairwise accuracy:** proportion of correctly ordered pairs, excluding oracle ties. Estimated ties receive half credit.
- **Kendall tau-b:** tie-aware rank correlation. Undefined if either ordering has no variation.
- **Best selection:** probability of choosing a true best forecaster under uniform random tie-breaking among estimated winners.
- **Selection regret:** expected excess oracle risk under the same tie-breaking rule.
- **Estimate coverage** and **runtime:** fraction of forecasters with finite estimates and fit/result runtime in seconds.

Absolute score/risk differences of at most 1e-12 are treated as ties. Ranking metrics apply across methods. For CollabEval, the inference summary below separately evaluates population Brier loss and intervals on their own scale.

A forecaster with no usable data gets NaN internally, serialized as JSON `null`. If any forecaster is unranked, all ranking metrics for that method/replicate are null: the evaluator does not silently score an easier subpopulation. Failures are retained with error messages and zero estimate coverage. Aggregate metrics report valid counts, failure counts, and partial-ranking counts; valid-only averages must be read alongside those counts. Standard errors are undefined for fewer than two valid repetitions.

## Reproducibility and outputs

All methods share exactly the same data within each replicate. Separate deterministic random streams control event probabilities, forecast errors, participation, market forecasts, outcomes, and each method. Method seeds use stable labels, not Python's randomized hash. Changing method order or adding a method does not change existing methods' data or seeds. Extending the number of repetitions preserves earlier repetitions.

Each output directory contains:

- `config.json`: fully resolved configuration.
- `metadata.json`: package/dependency versions, Python/platform, Git state where available, and source-file SHA-256 hashes.
- `replicates.jsonl`: aligned scores, oracle risks, seeds, observation counts, diagnostics, statuses, and metrics.
- `summary.json`: method averages and Monte Carlo standard errors, plus paired method differences with their own standard errors.

Runtime and machine metadata vary between runs. Scientific outputs are deterministic for the same environment and configuration. Full forecast matrices are not stored by default; reconstruct a world using the saved resolved simulation configuration and `world_seed`, then use `outcome_seed` with NumPy's default generator. Artifacts contain oracle information for analysis; never supply it to a ranking method. `runs/` is Git-ignored. Nothing is committed automatically.

## Additional experiments

Earlier complete, random, fixed-world, staggered-entry and two-period domain-shift scenarios remain runnable from their original paths, now with 30 ranked forecasters. Reproduce historical three- and five-forecaster results using published resolved configs or the [previous revision](https://github.com/listar2000/ai-forecast-eval/tree/2faf832/configs).

### CollabEval under random assignment

Run `configs/collabeval_random.yaml` through the usual CLI. All targets are ranked and the market is an auxiliary anchor. The `tuned_market` comparator substitutes market loss directly for SVD predictions, using the same model-specific tuning formula. Diagnostics contain asymptotic marginal intervals for population **mean Brier loss**, in input ID order. Scores are negative loss. The interval claim assumes representative events, independent assignment and stable cross-predictions. A structurally missing historical domain can invalidate it.

Empty histories have missing estimates. A singleton uses raw loss with an undefined interval. Constant predictions disable tuning. If a target supplies no training examples in a fold its SVD row starts at zero. Use `uv run python scripts/summarize_collabeval.py RUN_DIRECTORY` to check MSE, width and coverage against expected Brier loss under the uniform-event generator.

### Prospective paired comparisons

In `configs/collabeval_prospective.yaml`, four auxiliary forecasters answer all 1,000 events. Each ranked target receives 250 events sampled uniformly without replacement. The paired design gives every target the same subset. Change `paired_budget` to `independent_budget` for independent subsets at the same cost. Shorten `anchor_epsilons` to retain only the first anchor at the same seed. The ranked targets, their outcomes and their assignments are invariant to this change.

The optional `pair` selects two ranked IDs before seeing the observations. Algorithm 4 returns a separate left-minus-right **loss** gap (negative favors left), overlap count and marginal interval in each replicate's `pairwise_gap`. It tunes both predictors jointly, so the gap may differ from subtracting the leaderboard point estimates. The overlap term includes shared outcome covariance. With fewer than two observed events for either side, the contrast and interval are missing. The summary script above evaluates interval coverage, width and signed bias over valid replicates. This design evaluates a single prespecified contrast and makes no simultaneous ranking claim.
