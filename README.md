# AI Forecast Eval

When a new forecasting model arrives, some of the questions its predecessors answered have already resolved. Backfilling them would let the new model use information about the outcome. Comparing average scores on the questions each model actually answered creates a different problem. A model can appear stronger simply because it entered during an easier period or encountered more questions in its specialty.

**Our question is which forecasters would perform best on a common set of events, and how reliably we can recover that ordering from their overlapping histories.** Simulation lets us specify the answer before testing a ranking method.

## The forecasting experiment

For each binary event $j$, the simulator draws a probability $p_j$ and a single outcome $Y_j$ shared by all models. It generates the forecast $q_{ij}$ that each model $i$ would issue on every event. A participation mask selects which forecasts enter the leaderboard. Each estimator sees exactly the same observed reports and outcomes in a replicate.

An observed forecast incurs Brier loss $(q_{ij}-Y_j)^2$. Conditional on the forecast and the event probability, its expectation over the outcome is

$$
\mathbb{E}[(q_{ij}-Y_j)^2\mid p_j,q_{ij}]
= p_j(1-p_j)+(q_{ij}-p_j)^2.
$$

The first term is shared by everyone forecasting that event. Averaging over the same $J$ events therefore ranks models by their **common-panel risk**

$$
R_i=\frac{1}{J}\sum_{j=1}^J(q_{ij}-p_j)^2.
$$

Lower risk is better. The simulator knows this quantity for every forecaster, including those that answered only a few questions. True probabilities and hidden forecasts are reserved for evaluation.

## Four main settings

Each simulated benchmark has **30 ranked forecasters and 1,000 binary events**. Fifteen specialize in each of two topics. There are 500 questions per topic, shuffled into the same sequence for all four settings. Every forecaster is more accurate on their own topic, and some lose more accuracy than others outside it. The same market forecast is available on every event. Within a replicate, the only change across settings is which forecasts become visible.

| Setting | Who forecasts on each event? |
| --- | --- |
| [Everyone answers](configs/core/complete.yaml) | All 30 forecasters report on all 1,000 events. This measures ranking error from finite outcomes alone, given the forecasts. |
| [Completely missing at random](configs/core/mcar.yaml) | Flip an independent fair coin for each forecaster–event pair. |
| [Clustered by topic](configs/core/clustered.yaml) | A specialist answers 80% of questions in their stronger topic and 20% in the other, in expectation. The cross-topic reports connect the groups. |
| [Confidence-based abstention](configs/core/abstention.yaml) | Randomly choose 15 forecasters to withhold private forecasts strictly between 35% and 65%. The other 15 answer by fair coin. Everyone forms their forecast before the outcome is known. |

The three incomplete settings each yield 500 reports per forecaster in expectation. The clustered design uses a Bernoulli block model for who answers whom. The abstention design uses the forecaster’s private probability as a confidence threshold. The [design note](reading/participation-design.md) explains their precedents in forecasting tournaments, block modeling and selective prediction, including which parameters we chose ourselves.

## Ranking results

Each setting was run 200 times (seed 1234). A correct pair means the estimator ranks the lower-risk forecaster higher. Selecting the best is harder: it must pick the single lowest-risk forecaster among 30.

**Forecaster pairs correctly ordered (%)**

| Setting | Mean Brier | Peer Brier | Market-relative | Fixed effects | Tuned market | CollabEval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Everyone answers | 83.33 | 83.33 | 83.33 | 83.33 | 83.33 | 83.33 |
| Completely random | 67.97 | 77.19 | 72.32 | 77.19 | 73.40 | 68.40 |
| Clustered by topic | 64.24 | 74.60 | 68.36 | 74.21 | 69.69 | 65.07 |
| Confidence-based abstention | 66.02 | 77.86 | 72.78 | 77.94 | 69.65 | 64.50 |

**Runs selecting the best forecaster (%)**

| Setting | Mean Brier | Peer Brier | Market-relative | Fixed effects | Tuned market | CollabEval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Everyone answers | 25.50 | 25.50 | 25.50 | 25.50 | 25.50 | 25.50 |
| Completely random | 9.50 | 11.00 | 8.50 | 11.00 | 12.00 | 9.50 |
| Clustered by topic | 7.50 | 8.50 | 11.00 | 10.50 | 8.00 | 7.50 |
| Confidence-based abstention | 15.00 | 14.50 | 12.00 | 15.50 | 10.00 | 5.50 |

Peer adjustment and ForecastBench fixed effects gave the most accurate pair orderings in the three incomplete settings. Winning the leaderboard was much less reliable: even with every forecast visible, the true best forecaster won in only 25.5% of runs. [Experiment and reproduction guide](docs/experiments.md)

| Stage | What is implemented |
| --- | --- |
| [Simulate](src/forecast_eval/simulation/README.md) | Generate potential forecasts with constant or topic-specific error magnitudes. Apply one of the four reporting rules above. Resample entire worlds or only their outcomes. |
| [Estimate](src/forecast_eval/methods/README.md) | Rank by mean Brier loss, peer-adjusted loss, market-relative loss, forecaster and question fixed effects, or cross-fitted CollabEval Brier estimates. |
| [Evaluate](src/forecast_eval/evaluation/README.md) | Compare each ranking with the oracle using pairwise accuracy, Kendall’s tau-b, best-model selection, and selection regret. Paired replicates quantify Monte Carlo uncertainty in method comparisons. |

[Read the two-page research note](docs/research-note.pdf) for the research question, estimators, and latest controlled comparison. For weekly updates, edit the [printable source](docs/research-note.html) and rebuild with `uvx weasyprint docs/research-note.html docs/research-note.pdf`.

## Quick start

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run these commands from the repository root.

```bash
uv sync --locked
uv run forecast-eval configs/core/complete.yaml --output runs/first_run
uv run pytest -q
```

Open `runs/first_run/summary.json` for the ranking metrics and paired method comparisons. Choose a new output directory for each run.

## Repository layout

| Path | Purpose |
| --- | --- |
| [configs/](configs/) | The four main YAML configurations are in [configs/core/](configs/core/); earlier scenario families remain available |
| [simulation/](src/forecast_eval/simulation/) | Generate events, forecasts, participation masks, outcomes, and ground-truth skill |
| [methods/](src/forecast_eval/methods/) | Implement and register ranking methods using the shared [data and result types](src/forecast_eval/contracts.py) |
| [evaluation/](src/forecast_eval/evaluation/) | Compare estimated rankings with ground truth |
| [experiments/](src/forecast_eval/experiments/) | Run paired Monte Carlo repetitions and save results |
| [tests/](tests/) and [scripts/](scripts/) | Check implementation behavior and validate simulations against analytical expectations |
| [reading/](reading/README.md) | Papers and methodology references |

## Documentation

- [Running experiments, metrics, and output files](docs/experiments.md)
- [Adding a ranking method or simulation component](docs/extending.md)
- [Numerical validation results](docs/validation.md)
