# Running experiments

From the repository root, use `uv sync --locked` to install the package and development tools from `uv.lock`. After changing dependencies in `pyproject.toml`, run `uv lock` and include the updated lockfile with the change.

```bash
uv run forecast-eval configs/random_missingness.yaml --output runs/random_run
uv run python scripts/validate_simulations.py --output runs/new_validation
```

Choose a fresh output directory for each run. The CLI exits with status 0 for complete rankings, 1 for a failed fit or partial ranking, and 2 for invalid input. Ties can leave a metric undefined even when the ranking is complete.

## What is simulated

For event j, draw a true probability p_j uniformly from a configured interval. Forecaster i reports q_ij = p_j ± epsilon_i, with independent symmetric signs. Sample one Bernoulli outcome per event, shared across all forecasters. A separate participation mask determines which forecasts are visible to ranking methods. The optional market is another additive-error forecast for every event, with its own random stream.

The generator rejects error magnitudes that would put probabilities outside [0,1]; it does not clip forecasts. Uniform event probabilities can also be constant by using identical endpoints.

Ground-truth risk is the mean squared probability error over the **full common event set**, not over each model's observed subset. In this generator, it is epsilon_i squared. Expected Brier loss is p_j(1-p_j) + (q_ij-p_j)^2, so this oracle ranking also orders expected Brier losses on the common reference set. This is a specific estimand, not a universal definition of forecasting skill.

Methods receive an `ObservedForecasts` object containing IDs, masked forecasts, shared outcomes, and optional market forecasts. They do not receive true probabilities or hidden potential forecasts. Arrays are copied and read-only. Oracle data is retained separately for evaluation.

## Scenarios

| Config | Participation | Monte Carlo mode |
| --- | --- | --- |
| `configs/complete_overlap.yaml` | Every forecaster answers every event | Resample everything |
| `configs/random_missingness.yaml` | Independent observation probability 0.35 | Resample everything |
| `configs/staggered_participation.yaml` | Contiguous lifetimes spanning 60% of events | Resample everything |
| `configs/fixed_world.yaml` | Complete overlap | Hold probabilities, forecasts, market and mask fixed; resample outcomes |

Staggered entry follows the order of `epsilons`. The sample configuration puts the strongest forecaster first. Reverse the list to represent improving later entrants. Events are IID in all initial examples: temporal difficulty drift and strategic task selection are future mechanisms, not simulated implicitly.

The YAML files expose event count, probability range, forecaster errors, participation, market quality, seed, repetitions, methods, and metrics. Unknown keys and unsupported options are rejected. Repeat a method with different parameters by giving each entry a unique `label`.

### Domain specialization under staggered entry

Run `configs/domain_shift.yaml` to switch topics halfway through the event sequence.
The first floor(N/2) events use `epsilons` and the rest use `second_domain_epsilons`.
Only forecast error magnitudes change across topics. Both topics draw event probabilities
from the same distribution. The oracle still weights all events equally.

Each specialist answers 500 questions in its strong domain and 100 in its weak one.
Its expected excess Brier loss on that window is 0.00573, versus 0.0164 on the
full panel. The generalist has risk 0.01 on either panel. Thus both specialists
can appear better than the true winner. Set participation to `complete` with
the same seed for a control with identical potential forecasts and outcomes.

## Included methods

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

## CollabEval under random assignment

Run `configs/collabeval_random.yaml` through the usual CLI. All targets are ranked and the market is an auxiliary anchor. The `tuned_market` comparator substitutes market loss directly for SVD predictions, using the same model-specific tuning formula. Diagnostics contain asymptotic marginal intervals for population **mean Brier loss**, in input ID order. Scores are negative loss. The interval claim assumes representative events, independent assignment and stable cross-predictions. A structurally missing historical domain can invalidate it.

Empty histories have missing estimates. A singleton uses raw loss with an undefined interval. Constant predictions disable tuning. If a target supplies no training examples in a fold its SVD row starts at zero. Use `uv run python scripts/summarize_collabeval.py RUN_DIRECTORY` to check MSE, width and coverage against expected Brier loss under the uniform-event generator.

### Prospective paired comparisons

In `configs/collabeval_prospective.yaml`, four auxiliary forecasters answer all 1,000 events. Each ranked target receives 250 events sampled uniformly without replacement. The paired design gives every target the same subset. Change `paired_budget` to `independent_budget` for independent subsets at the same cost. Shorten `anchor_epsilons` to retain only the first anchor at the same seed. The ranked targets, their outcomes and their assignments are invariant to this change.

The optional `pair` selects two ranked IDs before seeing the observations. Algorithm 4 returns a separate left-minus-right **loss** gap (negative favors left), overlap count and marginal interval in each replicate's `pairwise_gap`. It tunes both predictors jointly, so the gap may differ from subtracting the leaderboard point estimates. The overlap term includes shared outcome covariance. With fewer than two observed events for either side, the contrast and interval are missing. The summary script above evaluates interval coverage, width and signed bias over valid replicates. This design evaluates a single prespecified contrast and makes no simultaneous ranking claim.
