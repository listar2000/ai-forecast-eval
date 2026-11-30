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

**Why the reference set matters.** In the two-topic scenario, a specialist has squared error 0.0004 on its strong topic and 0.0324 on its weak one. Its participation window contains five strong-topic questions for every weak one, giving risk 0.00573 on its own history. On the equally weighted full panel its risk is 0.0164. A generalist with risk 0.01 on both topics therefore wins on the common panel, even though the specialist looks better on its observed mix.

| Stage | What is implemented |
| --- | --- |
| [Simulate](src/forecast_eval/simulation/README.md) | Generate potential forecasts with constant or topic-specific error magnitudes. Observe a complete panel, a random subset, or staggered model lifetimes. Resample entire worlds or only their outcomes. |
| [Estimate](src/forecast_eval/methods/README.md) | Rank by mean Brier loss, peer-adjusted loss, market-relative loss, forecaster and question fixed effects, or cross-fitted CollabEval Brier estimates. |
| [Evaluate](src/forecast_eval/evaluation/README.md) | Compare each ranking with the oracle using pairwise accuracy, Kendall’s tau-b, best-model selection, and selection regret. Paired replicates quantify Monte Carlo uncertainty in method comparisons. |

[Read the two-page research note](docs/research-note.pdf) for the research question, estimators, and latest controlled comparison. For weekly updates, edit the [printable source](docs/research-note.html) and rebuild with `uvx weasyprint docs/research-note.html docs/research-note.pdf`.

## Quick start

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run these commands from the repository root.

```bash
uv sync --locked
uv run forecast-eval configs/complete_overlap.yaml --output runs/first_run
uv run pytest -q
```

Open `runs/first_run/summary.json` for the ranking metrics and paired method comparisons. Choose a new output directory for each run.

## Repository layout

| Path | Purpose |
| --- | --- |
| [configs/](configs/) | Runnable scenarios for complete overlap, random missingness, staggered participation, and repeated outcomes in a fixed world |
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
