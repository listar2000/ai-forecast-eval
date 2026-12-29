# What real forecasting data looks like

Scripts behind the deck https://claude.ai/artifact/2s66vJZ9n4Gb5c8t8Pxme6. They only read public data and do not change the simulator.
`ablation.py`, `fit_world.py` and `sensitivity.py` use `worlds.py`; the first also calls this repository's scoring methods.

## Data (not in the repository)

- Prophet Arena: `prophetarena/Prophet-Arena-Subset-3000` and `-1200` on Hugging Face (`subset.csv`).
- ForecastBench: processed forecast sets from forecastbench.org/datasets, and the 2024 human survey with resolutions from `forecastingresearch/forecastbench-datasets` (CC BY-SA 4.0). The public survey file is in Git LFS.

## Order of the scripts

`D` is the folder for derived files. Extra packages: pandas, pyarrow, scipy.

| Step | Command | Answers |
|---|---|---|
| 1 | `load_prophet.py subset.csv D/pa3000` | event and contract tables |
| 2 | `load_forecastbench.py <processed sets> D/fb`, `build_panel.py D/fb D/panel.parquet` | one row per forecaster and question |
| 3 | `build_humans.py <super> <public> <resolutions> D/humans.parquet` | human survey |
| 4 | `prophet_events.py D D/prophet.json` | prices, dependence, families, calibration, late prices |
| 5 | `skill_over_time.py D/panel.parquet D/skill` | skill by entry date, round difficulty |
| 6 | `forecast_errors.py`, `round_wobble.py`, `source_mix.py` (each with `D/panel.parquet`) | error size and sharing, movement by round, question sources |
| 7 | `holdout.py D/panel.parquet D/holdout.parquet`, again with `D/holdout_past.parquet past`, then `holdout_summary.py D` | which formula predicts the next round |
| 8 | `fit_world.py D/panel.parquet D/fit.json`, `ablation.py D/fit.json D/ablation.parquet 1000`, `sensitivity.py D/fit.json` | realistic simulator and what each feature changes |
| 9 | `figure_data.py D` | series drawn on the slides |

`results/` holds the summary numbers of the December 2026 run.

## Known limits

- True probabilities are unknown, so skill means scoring well.
- The shared-error level (0.45) in `fit_world.py` is assumed, not estimated. `sensitivity.py` checks 0 and 0.7.
- Families, events and round movement are measured but not yet part of `worlds.py`.
